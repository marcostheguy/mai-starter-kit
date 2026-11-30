"""One small function for the classifier: offline rules, OpenRouter, or Anthropic. stdlib only."""
import datetime
import json
import os
import re
import urllib.request

from . import config as C, privacy
from .secrets import get_secret, how_to_set

OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
ANTHROPIC = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = {"openrouter": "anthropic/claude-haiku-4.5", "anthropic": "claude-haiku-4-5"}  # check: pick any cheap model you like


class LLMError(Exception):
    pass


class Blocked(LLMError):
    """The privacy gate stopped the call. Nothing was sent."""


def _words(text):
    """Approximate word count."""
    if not text:
        return 0
    return len(text.split())


def _log_usage(cfg, provider, model, tier, purpose, ok=True, tokens_in=None, tokens_out=None, cost=None,
               extra=None):
    """One line per model call: time, provider, model, tier, tokens, cost, purpose. Never the prompt or the reply.
    A failure to write the log never stops the call. Optional extra dict for flags like know_write_failed."""
    rec = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "provider": provider, "model": model,
           "tier": tier, "purpose": purpose, "ok": ok, "tokens_in": tokens_in, "tokens_out": tokens_out, "cost": cost}
    if extra:
        rec.update(extra)
    try:
        p = usage_path(cfg)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


# Re-export log_usage for backward compatibility
log_usage = _log_usage


def _post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=dict(headers, **{"Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except Exception as e:
        raise LLMError("model call failed: %s" % e)


def usage_path(cfg):
    return C.private_dir(cfg) / "usage" / "log.jsonl"


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _write_routing_card(cfg, system, user, purpose, tier, call_ok, destinations, action, held,
                        tokens_in=None, tokens_out=None, cost=None, verification="verified",
                        route_decision=None, task=None, project="none", input_name=None,
                        path=None, authority=None, parents=None, kind=None, source="gateway",
                        privacy_class=None, class_source=None,
                        provider=None, model=None):
    """Write one routing card for a model call. Never raises (failure is logged in usage)."""
    try:
        from . import know
        # Compute full_text inside try so bad argument types still leave a usage flag
        try:
            full_text = system + "\n" + user
        except Exception:
            full_text = ""
            verification = "partial"      # bad arguments: the card says so, never 'verified'
        findings = privacy.scan(cfg, full_text)
        if privacy_class is None or class_source is None:
            local_available = bool(cfg.get("chat_audit", {}).get("local_model", ""))
            pc, cs = know.classify(cfg, path=path, findings=findings,
                                   authority=authority, parents=parents)
            if privacy_class is None:
                privacy_class = pc
            if class_source is None:
                class_source = cs

        # Compute route_decision: what route() WOULD choose
        if route_decision is None:
            local_available = bool(cfg.get("chat_audit", {}).get("local_model", ""))
            rd_dests, rd_action = know.route(cfg, privacy_class, local_available)
            route_decision = {"destinations": rd_dests, "action": rd_action}

        ph = None
        try:
            if destinations and "hold" not in [destinations[0]]:
                ph = know.payload_hash(cfg, full_text)
        except know.KnowError:
            verification = "partial"

        card = know.routing_card(
            task=task or purpose or "",
            project=project,
            input=input_name or (os.path.basename(path) if path else purpose) or "",
            size=_words(user),
            kind=kind or "other",
            privacy_class=privacy_class,
            class_source=class_source,
            held=held or {},
            destinations=destinations,
            action=action,
            owner="assistant",
            rung=1 if destinations and destinations[0].startswith("local:") else (2 if tier == "cheap" else (3 if tier == "strong" else None)),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost=cost,
            authority=authority or "unknown",
            purpose=purpose or "",
            source=source,
            verification=verification,
            payload_hash=ph,
            route_decision=route_decision,
        )
        know.write(cfg, card)
    except Exception:
        if provider is not None and model is not None:
            _log_usage(cfg, provider, model, tier, purpose, ok=call_ok,
                       tokens_in=tokens_in, tokens_out=tokens_out, cost=cost,
                       extra={"know_write_failed": True})


def chat(cfg, system, user, purpose="classify", tier="cheap",
         task=None, project="none", input_name=None, path=None,
         authority=None, parents=None, kind=None):
    """Call the cloud model through the privacy gate. Every call leaves a routing card."""
    m = cfg["models"]
    prov = m["classifier_provider"]
    model = m["classifier_model"] or DEFAULT_MODEL.get(prov, "")
    gate_ok = True
    try:
        privacy.gate(cfg, system + "\n" + user, "model call")
    except privacy.PrivacyBlock as e:
        gate_ok = False
        findings = e.findings
        held = {}
        for f in findings:
            held[f["category"]] = held.get(f["category"], 0) + f["count"]
        _write_routing_card(cfg, system, user, purpose, tier, False,
                            destinations=["hold"], action="hold", held=held,
                            verification="verified", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider=prov, model=model)
        raise Blocked(str(e))

    # Check enforce
    enforce = cfg.get("know", {}).get("enforce", False)
    if enforce:
        local_model_set = bool(cfg.get("chat_audit", {}).get("local_model", ""))
        from . import know
        full_text = system + "\n" + user
        findings = privacy.scan(cfg, full_text)
        pc, cs = know.classify(cfg, path=path, findings=findings,
                               authority=authority, parents=parents)
        rd_dests, rd_action = know.route(cfg, pc, local_model_set)
        if rd_action == "hold":
            held = {}
            for f in findings:
                held[f["category"]] = held.get(f["category"], 0) + f["count"]
            _write_routing_card(cfg, system, user, purpose, tier, False,
                                destinations=["hold"], action="hold", held=held,
                                verification="verified", route_decision={"destinations": rd_dests, "action": rd_action},
                                privacy_class=pc, class_source=cs,
                                task=task, project=project, input_name=input_name,
                                path=path, authority=authority, parents=parents,
                                kind=kind, source="gateway",
                                provider=prov, model=model)
            raise Blocked("held by the route table: %s" % pc)
        if rd_dests and rd_dests[0].startswith("local:"):
            # Route to local instead
            return chat_local(cfg, system, user, purpose=purpose,
                              task=task, project=project, input_name=input_name,
                              path=path, authority=authority, parents=parents, kind=kind)

    key = get_secret(m["key_name"])
    if not key:
        # Write partial card before raising
        _write_routing_card(cfg, system, user, purpose, tier, False,
                            destinations=["hold"], action="hold", held={},
                            verification="partial", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider=prov, model=model)
        raise LLMError("no key for '%s': %s" % (m["key_name"], how_to_set(m["key_name"])))
    try:
        if prov == "openrouter":
            out = _post(OPENROUTER, {"Authorization": "Bearer " + key},
                        {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            u = out.get("usage") or {}
            text, tin, tout, cost = out["choices"][0]["message"]["content"], u.get("prompt_tokens"), u.get("completion_tokens"), u.get("cost")
            dests = ["cloud:%s/%s" % (prov, model)]
        elif prov == "anthropic":
            out = _post(ANTHROPIC, {"x-api-key": key, "anthropic-version": "2023-06-01"},
                        {"model": model, "max_tokens": 400, "system": system, "messages": [{"role": "user", "content": user}]})
            u = out.get("usage") or {}
            text, tin, tout, cost = "".join(b.get("text", "") for b in out.get("content", [])), u.get("input_tokens"), u.get("output_tokens"), None
            dests = ["cloud:%s/%s" % (prov, model)]
        else:
            _write_routing_card(cfg, system, user, purpose, tier, False,
                                destinations=["hold"], action="hold", held={},
                                verification="partial", task=task, project=project,
                                input_name=input_name, path=path, authority=authority,
                                parents=parents, kind=kind, source="gateway",
                                provider=prov, model=model)
            raise LLMError("unknown provider: %s" % prov)
    except (LLMError, KeyError, IndexError, TypeError) as e:
        _log_usage(cfg, prov, model, tier, purpose, ok=False)
        _write_routing_card(cfg, system, user, purpose, tier, False,
                            destinations=["hold"], action="hold", held={},
                            verification="partial", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider=prov, model=model)
        raise e if isinstance(e, LLMError) else LLMError("unexpected reply from the model: %s" % e)

    # Success: write card and log
    _log_usage(cfg, prov, model, tier, purpose, True, _num(tin), _num(tout), _num(cost))
    _write_routing_card(cfg, system, user, purpose, tier, True,
                        destinations=dests, action="send", held={},
                        tokens_in=_num(tin), tokens_out=_num(tout), cost=_num(cost),
                        verification="verified", task=task, project=project,
                        input_name=input_name, path=path, authority=authority,
                        parents=parents, kind=kind, source="gateway",
                        provider=prov, model=model)
    return text


def extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise LLMError("no JSON in the reply")
    return json.loads(m.group(0))


def chat_local(cfg, system, user, purpose="chat_audit",
               task=None, project="none", input_name=None, path=None,
               authority=None, parents=None, kind=None):
    """The local tier: a model on YOUR computer (LM Studio, Ollama: an OpenAI-style server). Refuses any address that is not
    this computer, so nothing can leave. Logged like every call (counts only)."""
    import urllib.parse
    a = cfg["chat_audit"]

    # Enforce check: when enforce is on, health and never are held even for chat_local
    enforce = cfg.get("know", {}).get("enforce", False)
    if enforce:
        from . import know
        full_text = system + "\n" + user
        findings = privacy.scan(cfg, full_text)
        local_available = bool(cfg.get("chat_audit", {}).get("local_model", ""))
        pc, cs = know.classify(cfg, path=path, findings=findings,
                               authority=authority, parents=parents)
        if pc in ("health", "never"):
            held = {}
            for f in findings:
                held[f["category"]] = held.get(f["category"], 0) + f["count"]
            _write_routing_card(cfg, system, user, purpose, "local", False,
                                destinations=["hold"], action="hold", held=held,
                                verification="verified",
                                privacy_class=pc, class_source=cs,
                                task=task, project=project, input_name=input_name,
                                path=path, authority=authority, parents=parents,
                                kind=kind, source="gateway",
                                provider="local", model=a["local_model"] or "local")
            raise Blocked("held by the route table: %s" % pc)

    try:
        host = urllib.parse.urlparse(a["local_url"]).hostname
    except ValueError:
        host = None
    if host not in ("localhost", "127.0.0.1", "::1"):
        _write_routing_card(cfg, system, user, purpose, "local", False,
                            destinations=["hold"], action="hold", held={},
                            verification="partial", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider="local", model=a["local_model"] or "local")
        raise LLMError("the local model address must be this computer (localhost), not %s" % host)
    body = {"model": a["local_model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request(a["local_url"], data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # never through a proxy: the text stays on this computer
    try:
        with opener.open(req, timeout=600) as r:
            out = json.load(r)
    except Exception as e:
        _log_usage(cfg, "local", a["local_model"], "local", purpose, ok=False)
        _write_routing_card(cfg, system, user, purpose, "local", False,
                            destinations=["local:%s" % (a["local_model"] or "local")], action="send", held={},
                            verification="partial", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider="local", model=a["local_model"] or "local")
        raise LLMError("local model call failed: %s" % e)
    try:
        text = out["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise TypeError("no text")
    except (KeyError, IndexError, TypeError):
        _log_usage(cfg, "local", a["local_model"], "local", purpose, ok=False)
        _write_routing_card(cfg, system, user, purpose, "local", False,
                            destinations=["local:%s" % (a["local_model"] or "local")], action="send", held={},
                            verification="partial", task=task, project=project,
                            input_name=input_name, path=path, authority=authority,
                            parents=parents, kind=kind, source="gateway",
                            provider="local", model=a["local_model"] or "local")
        raise LLMError("unexpected reply from the local model")
    u = out.get("usage") or {}
    tin, tout = _num(u.get("prompt_tokens")), _num(u.get("completion_tokens"))
    _log_usage(cfg, "local", a["local_model"], "local", purpose, True, tin, tout, 0)
    _write_routing_card(cfg, system, user, purpose, "local", True,
                        destinations=["local:%s" % (a["local_model"] or "local")], action="send", held={},
                        tokens_in=tin, tokens_out=tout, cost=0,
                        verification="verified", task=task, project=project,
                        input_name=input_name, path=path, authority=authority,
                        parents=parents, kind=kind, source="gateway",
                        provider="local", model=a["local_model"] or "local")
    return text
