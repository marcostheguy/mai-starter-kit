"""One small function for the classifier: offline rules, OpenRouter, or Anthropic. stdlib only."""
import datetime
import json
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


def _post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=dict(headers, **{"Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except Exception as e:
        raise LLMError("model call failed: %s" % e)


def usage_path(cfg):
    return C.private_dir(cfg) / "usage" / "log.jsonl"


def log_usage(cfg, provider, model, tier, purpose, ok=True, tokens_in=None, tokens_out=None, cost=None):
    """One line per model call: time, provider, model, tier, tokens, cost, purpose. Never the prompt or the reply.
    A failure to write the log never stops the call."""
    rec = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "provider": provider, "model": model,
           "tier": tier, "purpose": purpose, "ok": ok, "tokens_in": tokens_in, "tokens_out": tokens_out, "cost": cost}
    try:
        p = usage_path(cfg)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def chat(cfg, system, user, purpose="classify", tier="cheap"):
    try:
        privacy.gate(cfg, system + "\n" + user, "model call")   # the one door every cloud call goes through
    except privacy.PrivacyBlock as e:
        raise Blocked(str(e))
    m = cfg["models"]
    prov = m["classifier_provider"]
    model = m["classifier_model"] or DEFAULT_MODEL.get(prov, "")
    key = get_secret(m["key_name"])
    if not key:
        raise LLMError("no key for '%s': %s" % (m["key_name"], how_to_set(m["key_name"])))
    try:
        if prov == "openrouter":
            out = _post(OPENROUTER, {"Authorization": "Bearer " + key},
                        {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            u = out.get("usage") or {}
            text, tin, tout, cost = out["choices"][0]["message"]["content"], u.get("prompt_tokens"), u.get("completion_tokens"), u.get("cost")
        elif prov == "anthropic":
            out = _post(ANTHROPIC, {"x-api-key": key, "anthropic-version": "2023-06-01"},
                        {"model": model, "max_tokens": 400, "system": system, "messages": [{"role": "user", "content": user}]})
            u = out.get("usage") or {}
            text, tin, tout, cost = "".join(b.get("text", "") for b in out.get("content", [])), u.get("input_tokens"), u.get("output_tokens"), None
        else:
            raise LLMError("unknown provider: %s" % prov)
    except (LLMError, KeyError, IndexError, TypeError) as e:
        log_usage(cfg, prov, model, tier, purpose, ok=False)
        raise e if isinstance(e, LLMError) else LLMError("unexpected reply from the model: %s" % e)
    log_usage(cfg, prov, model, tier, purpose, True, _num(tin), _num(tout), _num(cost))
    return text


def extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise LLMError("no JSON in the reply")
    return json.loads(m.group(0))


def chat_local(cfg, system, user, purpose="chat_audit"):
    """The local tier: a model on YOUR computer (LM Studio, Ollama: an OpenAI-style server). Refuses any address that is not
    this computer, so nothing can leave. Logged like every call (counts only)."""
    import urllib.parse
    a = cfg["chat_audit"]
    try:
        host = urllib.parse.urlparse(a["local_url"]).hostname
    except ValueError:
        host = None
    if host not in ("localhost", "127.0.0.1", "::1"):
        raise LLMError("the local model address must be this computer (localhost), not %s" % host)
    body = {"model": a["local_model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request(a["local_url"], data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # never through a proxy: the text stays on this computer
    try:
        with opener.open(req, timeout=600) as r:
            out = json.load(r)
    except Exception as e:
        raise LLMError("local model call failed: %s" % e)
    try:
        text = out["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise TypeError("no text")
    except (KeyError, IndexError, TypeError):
        log_usage(cfg, "local", a["local_model"], "local", purpose, ok=False)
        raise LLMError("unexpected reply from the local model")
    u = out.get("usage") or {}
    log_usage(cfg, "local", a["local_model"], "local", purpose, True, _num(u.get("prompt_tokens")), _num(u.get("completion_tokens")), 0)
    return text
