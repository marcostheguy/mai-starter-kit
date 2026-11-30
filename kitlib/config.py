"""Load the ONE settings file. Every script gets paths and names from here and nowhere else."""
import copy
import os
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
_tz_warned = False


def now(cfg):
    """The current time in the configured timezone. If the timezone data is missing (Windows without tzdata),
    fall back to the computer's local time and say so once, in one line."""
    global _tz_warned
    import datetime
    name = cfg["user"]["timezone"]
    try:
        import zoneinfo
        return datetime.datetime.now(zoneinfo.ZoneInfo(name))
    except Exception:
        if not _tz_warned:
            _tz_warned = True
            import sys
            print("warning: no timezone data for %r, so the computer's local clock is used. "
                  "Windows fix: py -3 -m pip install tzdata" % name, file=sys.stderr)
        return datetime.datetime.now()

DEFAULTS = {
    "user": {"name": "Friend", "timezone": "UTC"},
    "paths": {
        "vault": "~/MyVault",
        "private_dir": "~/MyVault-private",   # copies, logs, cards: outside the vault
        "inbox": "Inbox",                      # folder inside the vault
    },
    "modules": {
        "router": True, "review": True, "reel_reader": True, "backup": True,
        "snapshot": False, "chat_copy": True, "delta_pull": False,
        "ledger_data": True, "crm": True, "messages": False, "photos": False, "voice": False, "people": False, "models_refresh": False, "storage_check": True,
    },
    "models": {
        "classifier_provider": "offline",      # offline | openrouter | anthropic
        "classifier_model": "",
        "key_name": "openrouter",              # env var or keychain item that holds the key
        "escalation_threshold": 0.70,
        "never_send_terms": [],                # captures containing these never leave the machine
    },
    "snapshot": {"sources": [], "repo": "~/MyVault-private/snapshots"},
    "chat_copy": {"claude_projects_dir": "~/.claude/projects"},
    "chat_audit": {"local_url": "http://localhost:1234/v1/chat/completions", "local_model": ""},   # a model on your own computer (LM Studio, Ollama)
    "delta": {"topics": [], "out_dir": "~/MyVault-private/delta"},
    "ledger": {"pages": ["LEDGER.md"], "data_out": "~/MyVault-private/ledger/data.json"},
    "crm": {"dir": "People", "default_cadence_days": 60},
    "privacy": {"mode": "block", "log": True, "categories": ["never_send", "health", "id_number", "contact"],
                "extra_terms": [], "health_terms": [], "allow_terms": []},
    "backup": {"dest": "~/MyVault-backups", "keep": 7},
    "build_log": {"repo_roots": []},       # folders that hold your git repos (names and latest commit id only)
    "know": {                              # the know layer: routing cards, build cards, receipts (names and counts, never text)
        "default_class": "personal",
        "enforce": False,                   # false: cards record what the route table would do (log only); true: chat() follows it: personal goes to the local model or is held, health and never are held
        "classes": {},
        "routes": {"public": "cloud", "personal": "local", "health": "none", "never": "none", "unknown": "local"},
    },
    "reel": {"groq_key_name": "groq", "frames": 6},
}


class ConfigError(Exception):
    pass


def expand(p):
    return os.path.expanduser(os.path.expandvars(str(p)))


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def config_path(path=None):
    return pathlib.Path(path or os.environ.get("MAI_KIT_CONFIG") or ROOT / "config.toml")


def load(path=None):
    p = config_path(path)
    if not p.exists():
        raise ConfigError("No config at %s. Run: python3 setup.py" % p)
    with open(p, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError("Config %s is not valid TOML: %s" % (p, e))
    cfg = _merge(DEFAULTS, data)
    cfg["_path"] = str(p)
    return cfg


def vault(cfg):
    return pathlib.Path(expand(cfg["paths"]["vault"]))


def private_dir(cfg):
    return pathlib.Path(expand(cfg["paths"]["private_dir"]))


def inbox(cfg):
    return vault(cfg) / cfg["paths"]["inbox"]


def module_on(cfg, name):
    return bool(cfg["modules"].get(name, False))
