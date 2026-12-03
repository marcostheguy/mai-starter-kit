#!/usr/bin/env python3
"""mai_know hook — v0.5: one routing card per Claude Code tool call / prompt / session event.

Reads the hook payload from stdin as JSON (capped at 8 MB). Writes one line
of JSON to <MAI_KNOW_DIR>/YYYY-MM-DD.jsonl. Always exits 0; writes nothing
to stdout or stderr. Errors are logged as fixed codes to <dir>/errors.log
(capped at 100 KB), never payload text.

Kill switch: if <dir>/OFF exists, exit 0 immediately.

Events handled:
  PostToolUse, PostToolUseFailure, UserPromptSubmit,
  Stop, SubagentStop, SessionStart, SessionEnd.
Anything else: exit 0.

v0.2 adds: Bash test/build/outcome, per-session receipt state, Stop/SubagentStop
verification receipts, SessionStart/SessionEnd cards.

v0.3: race-free marker-file state (no read-modify-write); session/receipt
cards carry cwd's class; invalid session ids skip state entirely.

v0.5: one universal hook — case-blind class matching on every machine
(Mac, PC, friend kit). _WINDOWS stays only for things that really differ
(drive letters, ntpath)."""

import json
import ntpath
import os
import re
import secrets
import shutil
import sys
import time


# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

_WINDOWS = (os.name == "nt") or os.environ.get("MAI_KNOW_WINDOWS") == "1"  # v0.5: only for drive letters, ntpath, UNC

FORBIDDEN_KEYS = {"text", "content", "body", "prompt", "message", "transcript"}
MAX_STDIN = 8 * 1024 * 1024  # 8 MB

_TOOL_KIND_MAP = {
    "Read": "file",
    "Edit": "file",
    "Write": "file",
    "Glob": "file",
    "Grep": "file",
    "NotebookEdit": "file",
    "WebFetch": "web",
    "WebSearch": "web",
    "Bash": "code",
    "PowerShell": "code",  # v0.5: PowerShell treated identically to Bash
}

# Regex for safe bash command names
_BASH_SAFE_RE = re.compile(r'^[A-Za-z0-9._+-]{1,40}$')
# Regex to detect env assignment tokens (NAME=value)
_ENV_ASSIGN_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*=')
# Regex for valid session_id
_SESSION_ID_RE = re.compile(r'^[A-Za-z0-9._-]{1,80}$')

# Class strictness ordering: higher = stricter
_CLASS_ORDER = {"never": 3, "personal": 2, "unknown": 1, "public": 0}

# Exit code field names to check in tool_response
_EXIT_CODE_FIELDS = ("exit_code", "exitCode", "returncode", "code")

# Valid source/reason values for SessionStart/SessionEnd
_SESSION_SOURCE_VALUES = frozenset({
    "startup", "resume", "clear", "compact", "logout", "prompt_input_exit", "other",
})

# v0.3: marker file names
_MARKER_PROMPT = "prompt"
_MARKER_EDIT = "edit"
_MARKER_TEST_OK = "test_ok"
_MARKER_TEST_FAILED = "test_failed"


# ---------------------------------------------------------------------------
# Path normalisation (v0.5: universal case-blind)
# ---------------------------------------------------------------------------

def _win_norm(path):
    """Normalize a path for case-insensitive comparison — used on every machine.
    Lowercases, turns \\ to /, strips \\\\?\\ long-path prefix."""
    if not path:
        return path
    if path.startswith("\\\\?\\"):
        path = path[4:]
    return path.replace("\\", "/").lower()


def _win_is_path_like(token):
    """Check if a first token looks like a Windows path (has \\, /, or drive letter)."""
    if not token:
        return False
    if "/" in token:
        return True
    if "\\" in token:
        return True
    # Drive letter: e.g. C: or D:
    if len(token) >= 2 and token[1] == ":" and token[0].isalpha():
        return True
    return False


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _iso_now():
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


def _today():
    return time.strftime("%Y-%m-%d", time.localtime())


def _hex(n=4):
    return "".join(secrets.choice("0123456789abcdef") for _ in range(n))


def _new_id(prefix):
    t = time.strftime("%Y%m%d-%H%M%S", time.localtime())
    return "%s-%s-%s" % (prefix, t, _hex())


def _know_dir():
    """Resolve the know directory: --know-dir PATH (argv), then $MAI_KNOW_DIR, then ~/.mai-know.
    Friend kit: the only change from the reviewed v0.5 hook is the --know-dir argument."""
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--know-dir" and i + 1 < len(argv) and argv[i + 1]:
            return argv[i + 1]
        if a.startswith("--know-dir=") and len(a) > len("--know-dir="):
            return a[len("--know-dir="):]
    env = os.environ.get("MAI_KNOW_DIR", "")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".mai-know")


# ---------------------------------------------------------------------------
# classes.json loading
# ---------------------------------------------------------------------------

def _load_classes(dir_path):
    """Load classes.json from dir_path. Return {} on any failure.
    Returns {expanded_prefix: privacy_class, ...}.
    """
    p = os.path.join(dir_path, "classes.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    home = os.path.expanduser("~")
    out = {}
    for k, v in raw.items():
        # v0.5: skip placeholder keys (start with '<')
        if isinstance(k, str) and k.startswith("<"):
            continue
        if k.startswith("~/"):
            k = os.path.join(home, k[2:])
        elif k.startswith("~"):
            k = home + k[1:]
        out[k] = v
    return out


# ---------------------------------------------------------------------------
# classification
# ---------------------------------------------------------------------------

def _classify(path, classes):
    """Return (privacy_class, class_source, matched_expanded_prefix).

    When classes is empty (no map loaded): returns ('unknown', 'no_map', None).
    When path doesn't match any prefix: returns ('unknown', 'default', None).

    v0.5: case-blind matching on every machine — lowercases, turns \\ to /,
    strips \\\\?\\ prefix. Returns the prefix as written in classes.json.
    """
    if not classes:
        return "unknown", "no_map", None

    if not path:
        return "unknown", "default", None

    norm = path.replace("\\", "/")
    # v0.5: UNC paths always fail closed → unknown (Windows only)
    if _WINDOWS and norm.startswith("//") and not norm.startswith("//?/"):
        return "unknown", "default", None
    # Strip \\\\?\\ long-path prefix
    if norm.startswith("//?/"):
        norm = norm[4:]
    norm = norm.lower().rstrip("/")

    best_len = -1
    best_cls = "unknown"
    best_prefix = None

    for prefix, cls in classes.items():
        norm_p = prefix.replace("\\", "/")
        if norm_p.startswith("//?/"):
            norm_p = norm_p[4:]
        norm_p = norm_p.lower().rstrip("/")
        if norm == norm_p or norm.startswith(norm_p + "/"):
            if len(norm_p) > best_len:
                best_len = len(norm_p)
                best_cls = cls
                best_prefix = prefix

    if best_len >= 0:
        return best_cls, "provenance", best_prefix
    return "unknown", "default", None


def _stricter_class(a, b):
    """Return the stricter of two privacy classes (never > personal > unknown > public)."""
    if _CLASS_ORDER.get(a, 0) >= _CLASS_ORDER.get(b, 0):
        return a
    return b


# ---------------------------------------------------------------------------
# target path resolution for classification
# ---------------------------------------------------------------------------

def _abs_path(p, cwd):
    """Expand ~, resolve relative to cwd, normpath. No realpath (no symlinks)."""
    if not p:
        return p
    p = os.path.expanduser(p)
    if _WINDOWS:
        # Windows absolute paths: drive letter, UNC, or long-path prefix
        is_abs = False
        if len(p) >= 2 and p[1] == ":" and p[0].isalpha():
            # C:\... or C:...
            is_abs = True
        elif p.startswith("\\\\"):
            # UNC or \\?\ prefix
            is_abs = True
        elif os.path.isabs(p):
            # Forward-slash absolute paths
            is_abs = True
    else:
        is_abs = os.path.isabs(p)
    if not is_abs:
        p = os.path.join(cwd, p)
    return os.path.normpath(p)


def _resolve_target(tool_name, tool_input, cwd):
    """Return (target_path, is_explicit) for classification.

    For Bash (v0.2 0a): returns the resolved script path when the first
    non-env token looks like a path (contains '/').

    is_explicit=True means the target came from a file/glob path field
    and should be used for classification instead of cwd.
    """
    if not isinstance(tool_input, dict):
        return None, False

    if tool_name in ("Read", "Edit", "Write", "NotebookEdit"):
        fp = (
            tool_input.get("file_path", "")
            or tool_input.get("notebook_path", "")
            or tool_input.get("path", "")
        )
        if fp:
            return _abs_path(fp, cwd), True
        return None, False

    if tool_name in ("Glob", "Grep"):
        fp = tool_input.get("path", "")
        if fp:
            return _abs_path(fp, cwd), True
        return None, False  # no path → use cwd

    # v0.2 0a: Bash with script path
    # v0.5: PowerShell treated like Bash
    if tool_name in ("Bash", "PowerShell"):
        cmd = tool_input.get("command", "")
        if isinstance(cmd, str):
            first_token = _bash_first_token(cmd)
            if first_token:
                is_path = bool("/" in first_token or (_WINDOWS and _win_is_path_like(first_token)))
                if is_path:
                    return _abs_path(first_token, cwd), True
        return None, False

    return None, False


# ---------------------------------------------------------------------------
# Bash helpers
# ---------------------------------------------------------------------------

def _bash_first_token(cmd):
    """Extract the first non-env-assignment token from a Bash command string.
    Strips surrounding quotes. Returns None if no command token found.
    """
    if not cmd or not isinstance(cmd, str):
        return None
    s = cmd.strip()
    if not s:
        return None
    tokens = s.split()
    for token in tokens:
        if _ENV_ASSIGN_RE.match(token):
            continue
        # Strip surrounding matching quotes
        if len(token) >= 2:
            if (token[0] == '"' and token[-1] == '"') or (token[0] == "'" and token[-1] == "'"):
                token = token[1:-1]
        if token:
            return token
    return None


def _bash_input(cmd):
    """Return a safe first-word for Bash commands. (v0.1 Fix 2)

    1. Split by whitespace
    2. Skip leading NAME=value tokens (env assignments)
    3. Take the basename of the first remaining token
    4. Strip surrounding quotes (single or double)
    5. Keep only if matches ^[A-Za-z0-9._+-]{1,40}$, else "command"
    """
    if not cmd or not isinstance(cmd, str):
        return ""
    s = cmd.strip()
    if not s:
        return ""

    tokens = s.split()
    for token in tokens:
        if _ENV_ASSIGN_RE.match(token):
            continue
        # v0.5: use ntpath.basename for Windows backslash splitting
        if _WINDOWS:
            base = ntpath.basename(token)
        else:
            base = os.path.basename(token)
        if len(base) >= 2:
            if (base[0] == '"' and base[-1] == '"') or (base[0] == "'" and base[-1] == "'"):
                base = base[1:-1]
        if not base:
            continue
        if _BASH_SAFE_RE.match(base):
            return base
        return "command"

    return ""


def _is_test_command(cmd, first_token):
    """Determine if a Bash command is running tests. (v0.2 1)

    Checks the command string for known test patterns, then the
    first non-env token's basename for test-file naming conventions.
    """
    if not cmd or not isinstance(cmd, str):
        return False
    s = cmd.strip()
    if "pytest" in s:
        return True
    if "-m unittest" in s:
        return True
    if "npm test" in s or "npm run test" in s:
        return True
    if "go test" in s:
        return True
    if "cargo test" in s:
        return True
    if "swift test" in s:
        return True
    if "xcodebuild test" in s:
        return True
    if "make test" in s:
        return True
    # Check all non-env tokens for test_*.py or *_test.py basenames
    tokens = s.split()
    for token in tokens:
        if _ENV_ASSIGN_RE.match(token):
            continue
        # v0.5: use ntpath.basename for Windows backslash splitting
        if _WINDOWS:
            base = ntpath.basename(token)
        else:
            base = os.path.basename(token)
        if len(base) >= 2:
            if (base[0] == '"' and base[-1] == '"') or (base[0] == "'" and base[-1] == "'"):
                base = base[1:-1]
        if base.endswith(".py"):
            if base.startswith("test_") or base.endswith("_test.py"):
                return True
    return False


def _is_build_command(cmd, first_token):
    """Determine if a Bash command is a build. (v0.2 1)"""
    if not cmd or not isinstance(cmd, str):
        return False
    s = cmd.strip()
    if "npm run build" in s:
        return True
    if "go build" in s:
        return True
    if "cargo build" in s:
        return True
    if "swift build" in s:
        return True
    if "xcodebuild" in s and "xcodebuild test" not in s:
        return True
    if first_token == "make" and "make test" not in s:
        return True
    return False


def _get_exit_code(tool_response):
    """Extract integer exit code from tool_response. Returns None if not found."""
    if not isinstance(tool_response, dict):
        return None
    for field in _EXIT_CODE_FIELDS:
        val = tool_response.get(field)
        if isinstance(val, int):
            return val
    return None


def _bash_outcome(event, tool_response):
    """Determine Bash outcome: 'ok', 'failed', or 'unknown'. (v0.2 1)"""
    if event == "PostToolUseFailure":
        return "failed"
    code = _get_exit_code(tool_response)
    if code is not None:
        return "failed" if code != 0 else "ok"
    if event == "PostToolUse":
        return "ok"
    return "unknown"


# ---------------------------------------------------------------------------
# input sanitisation (privacy core)
# ---------------------------------------------------------------------------

def _shorten_path(p):
    """Replace home dir with ~, cap at 120 chars.
    v0.5: case-insensitive home comparison on every machine."""
    if not p:
        return ""
    home = os.path.expanduser("~")
    if _win_norm(p).startswith(_win_norm(home)):
        p = "~" + p[len(home):]
    return p[:120]


def _shorten_matched_prefix(expanded_prefix):
    """Turn an expanded prefix into ~/... form.
    v0.5: case-insensitive home comparison on every machine."""
    if not expanded_prefix:
        return ""
    home = os.path.expanduser("~")
    if _win_norm(expanded_prefix).startswith(_win_norm(home)):
        return "~" + expanded_prefix[len(home):]
    return expanded_prefix


def _never_input(matched_expanded_prefix):
    """For never-class targets: matched prefix shortened + /…"""
    p = _shorten_matched_prefix(matched_expanded_prefix)
    return (p + "/…")[:120]


def _host_from(url):
    """Extract hostname only: drop scheme, userinfo, port, path, query, fragment.
    Lowercase. No userinfo or port ever leaks. (Fix 3)"""
    if not url:
        return ""
    s = url.strip()
    if "://" in s:
        s = s.split("://", 1)[1]
    s = s.split("/")[0].split("?")[0].split("#")[0]
    if "@" in s:
        s = s.rsplit("@", 1)[-1]
    if ":" in s:
        s = s.rsplit(":", 1)[0]
    host = s.lower()
    return host[:120]


def _input_for(tool_name, tool_input, privacy_class, matched_prefix, cwd, classes):
    """Return a safe input string (≤120 chars, never the actual content)."""
    is_never = privacy_class == "never"

    # v0.4 item 1: public/personal → shortened path; never → truncated prefix;
    # unknown/no_map → fixed label
    _show_path = privacy_class in ("public", "personal")

    if tool_name in ("Read", "Edit", "Write", "NotebookEdit"):
        fp = ""
        if isinstance(tool_input, dict):
            fp = (
                tool_input.get("file_path", "")
                or tool_input.get("notebook_path", "")
                or tool_input.get("path", "")
            )
        elif isinstance(tool_input, str):
            fp = tool_input

        if is_never and matched_prefix:
            return _never_input(matched_prefix)
        if _show_path:
            return _shorten_path(fp)
        return "file"

    if tool_name in ("Glob", "Grep"):
        fp = ""
        if isinstance(tool_input, dict):
            fp = tool_input.get("path", "") or tool_input.get("search_path", "") or ""
        elif isinstance(tool_input, str):
            fp = tool_input

        if is_never and matched_prefix:
            return _never_input(matched_prefix)
        # v0.2 0b: Grep/Glob with no path → shortened cwd
        if not fp:
            if cwd:
                cwd_class, _, cwd_matched = _classify(cwd, classes) if classes else ("unknown", "no_map", None)
                if cwd_class == "never" and cwd_matched:
                    return _never_input(cwd_matched)
                if cwd_class in ("public", "personal"):
                    return _shorten_path(cwd)
                return "folder"
            return ""
        if _show_path:
            return _shorten_path(fp)
        return "folder"

    if tool_name == "WebFetch":
        url = ""
        if isinstance(tool_input, dict):
            url = tool_input.get("url", "") or tool_input.get("link", "") or ""
        elif isinstance(tool_input, str):
            url = tool_input
        return _host_from(url)

    if tool_name == "WebSearch":
        return "web search"

    # v0.5: PowerShell treated identically to Bash
    if tool_name in ("Bash", "PowerShell"):
        cmd = ""
        if isinstance(tool_input, dict):
            cmd = tool_input.get("command", "")
        elif isinstance(tool_input, str):
            cmd = tool_input

        # v0.2 0a / v0.4 item 2: if first token is a path, classify it;
        # basename only when script class is 'public', otherwise 'script'
        # v0.5: Windows path detection includes \\ and drive letters
        first_token = _bash_first_token(cmd)
        is_path = bool(first_token and (
            "/" in first_token or (_WINDOWS and _win_is_path_like(first_token))
        ))
        if is_path and classes:
            script_path = _abs_path(first_token, cwd)
            script_class, _, _ = _classify(script_path, classes)
            if script_class == "public":
                return _bash_input(cmd)
            else:
                return "script"
        # v0.4 item 2: no map or no match → "script" for path-like tokens
        if is_path:
            return "script"
        return _bash_input(cmd)

    if tool_name.startswith("mcp__"):
        return tool_name

    return ""


def _kind_for(tool_name):
    if tool_name in _TOOL_KIND_MAP:
        return _TOOL_KIND_MAP[tool_name]
    if tool_name.startswith("mcp__"):
        return "other"
    return "other"


# ---------------------------------------------------------------------------
# forbidden-key check on every string value in the card
# ---------------------------------------------------------------------------

def _has_forbidden_keys(obj):
    """Return True if any dict key (case-insensitive) is in FORBIDDEN_KEYS."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in FORBIDDEN_KEYS:
                return True
            if isinstance(v, (dict, list)):
                if _has_forbidden_keys(v):
                    return True
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                if _has_forbidden_keys(item):
                    return True
    return False


# ---------------------------------------------------------------------------
# error logging
# ---------------------------------------------------------------------------

def _log_error(dir_path, code):
    """Append one line to <dir>/errors.log, capped at 100 KB.
    code is a fixed token like 'bad_json', never payload text.
    """
    try:
        p = os.path.join(dir_path, "errors.log")
        try:
            st = os.stat(p)
            if st.st_size > 100 * 1024:
                return
        except FileNotFoundError:
            pass
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S ", time.localtime()) + code.strip() + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# v0.3: race-free marker file state (replaces JSON state files)
# ---------------------------------------------------------------------------

def _marker_dir(dir_path, session_id):
    """Return the path to a session's marker directory."""
    return os.path.join(dir_path, "state", session_id)


def _touch_marker(dir_path, session_id, marker_name):
    """Create or touch a marker file for the given session.
    Creates the session folder (mode 700) and marker file (mode 600).
    Uses os.utime with time.time_ns() to update mtime.
    v0.4 item 4: mtime never moves backwards — after creating the file,
    reads current st_mtime_ns and sets max(now_ns, current_ns + 1).
    Tie rule (equal test_ok/test_failed → 'failed') is preserved.
    """
    mdir = _marker_dir(dir_path, session_id)
    try:
        os.makedirs(mdir, exist_ok=True)
        os.chmod(mdir, 0o700)
    except OSError:
        pass

    path = os.path.join(mdir, marker_name)
    try:
        # Create the file if it doesn't exist, ensure mode 600
        fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
        os.close(fd)
        os.chmod(path, 0o600)
        # Touch with nanosecond precision; never move backwards
        now_ns = time.time_ns()
        try:
            cur_ns = os.stat(path).st_mtime_ns
        except OSError:
            cur_ns = 0
        target_ns = max(now_ns, cur_ns + 1)
        os.utime(path, ns=(target_ns, target_ns))
    except OSError:
        pass


def _read_marker_ns(dir_path, session_id, marker_name):
    """Read the st_mtime_ns of a marker file. Returns 0 if the file doesn't exist."""
    path = os.path.join(_marker_dir(dir_path, session_id), marker_name)
    try:
        return os.stat(path).st_mtime_ns
    except (FileNotFoundError, OSError):
        return 0


def _read_markers(dir_path, session_id):
    """Read all marker mtimes for a session. Returns dict with nanosecond timestamps.
    Keys: last_prompt_time, last_edit_time, test_ok_ns, test_failed_ns.
    Also derives: last_test_time (max of ok/failed), last_test_outcome.
    """
    prompt_ns = _read_marker_ns(dir_path, session_id, _MARKER_PROMPT)
    edit_ns = _read_marker_ns(dir_path, session_id, _MARKER_EDIT)
    test_ok_ns = _read_marker_ns(dir_path, session_id, _MARKER_TEST_OK)
    test_failed_ns = _read_marker_ns(dir_path, session_id, _MARKER_TEST_FAILED)

    last_test_ns = max(test_ok_ns, test_failed_ns)
    if last_test_ns == 0:
        last_test_outcome = ""
    elif test_ok_ns > test_failed_ns:
        last_test_outcome = "ok"
    else:
        # v0.4 item 4: tie rule — equal mtimes → "failed"
        last_test_outcome = "failed"

    return {
        "last_prompt_time": prompt_ns / 1e9,   # convert ns to seconds for comparison
        "last_edit_time": edit_ns / 1e9,
        "last_test_time": last_test_ns / 1e9,
        "last_test_outcome": last_test_outcome,
    }


def _delete_marker_dir(dir_path, session_id):
    """Remove the session's marker directory tree. Ignore errors."""
    mdir = _marker_dir(dir_path, session_id)
    try:
        shutil.rmtree(mdir)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# receipt verification (v0.3: uses marker-file state)
# ---------------------------------------------------------------------------

def _receipt_verification(markers):
    """Determine verification from marker-derived state.

    Returns (verification, note).

    'verified': no edit this turn, or a test passed after the last edit.
    'unverified': with one of three specific notes.
    """
    last_prompt = markers.get("last_prompt_time", 0)
    last_edit = markers.get("last_edit_time", 0)
    last_test = markers.get("last_test_time", 0)
    last_test_outcome = markers.get("last_test_outcome", "")

    # No edit this turn → verified
    if last_edit < last_prompt:
        return "verified", ""

    # Edit this turn — check tests
    if last_test >= last_edit:
        # A test was run after the last edit
        if last_test_outcome == "ok":
            return "verified", ""
        else:
            return "unverified", "last test failed"
    else:
        # No test was run after the last edit
        if last_test_outcome == "ok":
            # There was a passing test, but it's now stale
            return "unverified", "edited after last passing test"
        else:
            return "unverified", "no test run after edit"


# ---------------------------------------------------------------------------
# cwd classification helper (v0.3 item 3)
# ---------------------------------------------------------------------------

def _cwd_classification(cwd, classes):
    """Return (privacy_class, class_source, confidence) for a cwd path."""
    if not classes:
        return "unknown", "no_map", 0.0
    cls, src, _ = _classify(cwd, classes)
    if src == "provenance":
        return cls, src, 1.0
    return cls, src, 0.5


# ---------------------------------------------------------------------------
# card builders
# ---------------------------------------------------------------------------

def _base_card(session_id, cwd, classes):
    """Return a dict with fields common to all card types."""
    # Classify cwd for project
    if classes:
        cwd_cls, _, cwd_matched = _classify(cwd, classes)
    else:
        cwd_cls = "unknown"
        cwd_matched = None

    # v0.4 item 3: project varies by cwd class
    if cwd_cls == "never":
        project = "never"
    elif cwd_cls == "personal":
        # last component of matched prefix, never deeper
        if cwd_matched:
            project = cwd_matched.rstrip("/").rsplit("/", 1)[-1]
        else:
            project = "unknown"
    elif cwd_cls == "unknown":
        project = "unknown"
    elif cwd:
        project = cwd.rstrip("/").rsplit("/", 1)[-1]
    else:
        project = "none"

    return {
        "type": "routing_card",
        "id": _new_id("rc"),
        "time": _iso_now(),
        "task": session_id,
        "project": project,
        "size": 0,
    }


def _append_and_write(dir_path, card_fields):
    """Append a card as one JSON line to the day file. Returns True on success."""
    card = dict(card_fields)

    if _has_forbidden_keys(card):
        _log_error(dir_path, "forbidden_key")
        return False

    day_file = os.path.join(dir_path, "%s.jsonl" % _today())
    try:
        os.makedirs(dir_path, exist_ok=True)
        os.chmod(dir_path, 0o700)
    except OSError:
        pass

    line = json.dumps(card, ensure_ascii=False) + "\n"
    try:
        fd = os.open(day_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    except OSError:
        _log_error(dir_path, "write_failed")
        return False
    try:
        data = line.encode("utf-8")
        while data:
            n = os.write(fd, data)
            data = data[n:]
    finally:
        os.close(fd)
    return True


def _write_session_card(dir_path, session_id, cwd, classes, label, source, reason):
    """Write a SessionStart or SessionEnd card. (v0.2 4, updated v0.3 item 3)"""
    base = _base_card(session_id, cwd, classes)
    cls, src, conf = _cwd_classification(cwd, classes)

    card = {
        **base,
        "input": label,       # "start" or "end"
        "kind": "session",
        "privacy_class": cls,
        "class_source": src,
        "held": {},
        "destinations": ["cloud:anthropic"],
        "places": 1,
        "action": "send",
        "owner": "assistant",
        "rung": 3,
        "confidence": conf,
        "tokens_in": None,
        "tokens_out": None,
        "cost": None,
        "build_card": None,
        "note": "",
        "authority": "unknown",
        "purpose": "",
        "derived_from": [],
        "source": "hook",
        "verification": "verified",
        "payload_hash": None,
        "route_decision": None,
    }
    # Add source/reason only if it's a known Claude Code value
    if isinstance(source, str) and source in _SESSION_SOURCE_VALUES:
        card["session_source"] = source
    if isinstance(reason, str) and reason in _SESSION_SOURCE_VALUES:
        card["session_reason"] = reason

    _append_and_write(dir_path, card)


def _write_receipt_card(dir_path, session_id, cwd, classes, label):
    """Write a Stop or SubagentStop receipt card. (v0.2 3, updated v0.3 items 1+3)"""
    # Only read markers for valid session_ids
    if session_id != "invalid":
        markers = _read_markers(dir_path, session_id)
    else:
        markers = {}

    verification, note = _receipt_verification(markers)

    base = _base_card(session_id, cwd, classes)
    cls, src, conf = _cwd_classification(cwd, classes)

    card = {
        **base,
        "input": label,       # "turn end" or "subagent end"
        "kind": "receipt",
        "privacy_class": cls,
        "class_source": src,
        "held": {},
        "destinations": ["cloud:anthropic"],
        "places": 1,
        "action": "send",
        "owner": "assistant",
        "rung": 3,
        "confidence": conf,
        "tokens_in": None,
        "tokens_out": None,
        "cost": None,
        "build_card": None,
        "note": note,
        "authority": "unknown",
        "purpose": "",
        "derived_from": [],
        "source": "hook",
        "verification": verification,
        "payload_hash": None,
        "route_decision": None,
    }
    _append_and_write(dir_path, card)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    # --help, or a terminal on stdin (run by hand, not by Claude Code): print the usage and exit,
    # instead of waiting forever for a payload that will never come (fix 2026-12-03).
    if any(a in ("-h", "--help") for a in sys.argv[1:]) or sys.stdin is None or sys.stdin.isatty():
        print((__doc__ or "").strip())
        sys.exit(0)
    try:
        dir_path = _know_dir()

        # Kill switch
        if os.path.isfile(os.path.join(dir_path, "OFF")):
            sys.exit(0)

        # Read payload from stdin with 8 MB cap
        raw = sys.stdin.buffer.read(MAX_STDIN + 1)
        if len(raw) > MAX_STDIN:
            _log_error(dir_path, "oversize")
            sys.exit(0)

        if not raw:
            sys.exit(0)

        text = raw.decode("utf-8", errors="replace")
        try:
            payload = json.loads(text)
        except ValueError:
            _log_error(dir_path, "bad_json")
            sys.exit(0)

        if not isinstance(payload, dict):
            _log_error(dir_path, "not_dict")
            sys.exit(0)

        event = payload.get("hook_event_name", "")

        # session_id validation
        session_id = str(payload.get("session_id", ""))
        valid_session = bool(_SESSION_ID_RE.match(session_id))
        if not valid_session:
            session_id = "invalid"

        cwd = str(payload.get("cwd", ""))

        # Load classes
        classes = _load_classes(dir_path)

        # ---- v0.2: SessionStart / SessionEnd (item 4) ----
        if event == "SessionStart":
            source = str(payload.get("source", ""))
            reason = str(payload.get("reason", ""))
            _write_session_card(dir_path, session_id, cwd, classes, "start", source, reason)
            sys.exit(0)

        if event == "SessionEnd":
            source = str(payload.get("source", ""))
            reason = str(payload.get("reason", ""))
            _write_session_card(dir_path, session_id, cwd, classes, "end", source, reason)
            # v0.3: remove marker directory instead of single state file
            if valid_session:
                _delete_marker_dir(dir_path, session_id)
            sys.exit(0)

        # ---- v0.2: Stop / SubagentStop (item 3) ----
        if event == "Stop":
            _write_receipt_card(dir_path, session_id, cwd, classes, "turn end")
            sys.exit(0)

        if event == "SubagentStop":
            _write_receipt_card(dir_path, session_id, cwd, classes, "subagent end")
            sys.exit(0)

        # ---- Original events ----
        if event not in ("PostToolUse", "PostToolUseFailure", "UserPromptSubmit"):
            sys.exit(0)

        # --- Extract fields ---

        # Initialize with safe defaults
        kind = "other"
        inp = ""

        if event == "UserPromptSubmit":
            tool_name = ""
            tool_input = ""
            owner = "user"
            kind = "message"
            inp = "prompt"
        else:
            tool_name = str(payload.get("tool_name", ""))
            tool_input = payload.get("tool_input", "")
            owner = "assistant"

        # --- Classification ---
        if not classes:
            _log_error(dir_path, "no_map")
            privacy_class = "unknown"
            class_source = "no_map"
            matched_prefix = None
            target_for_class = None
        else:
            if event == "UserPromptSubmit":
                target_for_class = None
            else:
                target_for_class, _ = _resolve_target(tool_name, tool_input, cwd)

            # v0.2 0a: Bash class = stricter of cwd class and script-path class
            # v0.5: PowerShell treated identically to Bash
            if tool_name in ("Bash", "PowerShell") and target_for_class and classes:
                cwd_cls, _, _ = _classify(cwd, classes)
                script_cls, script_src, script_matched = _classify(target_for_class, classes)
                privacy_class = _stricter_class(cwd_cls, script_cls)
                class_source = "provenance" if script_src == "provenance" else "default"
                matched_prefix = script_matched
            else:
                classify_path = target_for_class if target_for_class else cwd
                privacy_class, class_source, matched_prefix = _classify(classify_path, classes)

        # --- Project (v0.4 item 3: class-aware) ---
        if classes:
            cwd_class, _, cwd_matched_for_project = _classify(cwd, classes)
        else:
            cwd_class = "unknown"
            cwd_matched_for_project = None

        if cwd_class == "never":
            project = "never"
        elif cwd_class == "personal":
            if cwd_matched_for_project:
                project = cwd_matched_for_project.rstrip("/").rsplit("/", 1)[-1]
            else:
                project = "unknown"
        elif cwd_class == "unknown":
            project = "unknown"
        elif cwd:
            project = cwd.rstrip("/").rsplit("/", 1)[-1]
        else:
            project = "none"

        # --- Input & kind (for non-prompt events) ---
        if event != "UserPromptSubmit":
            kind = _kind_for(tool_name)
            inp = _input_for(tool_name, tool_input, privacy_class, matched_prefix, cwd, classes)

        # --- Confidence ---
        if class_source == "provenance":
            confidence = 1.0
        elif class_source == "no_map":
            confidence = 0.0
        else:
            confidence = 0.5

        # --- Note ---
        note = "failed" if event == "PostToolUseFailure" else ""

        # --- Build card ---
        card = {
            "type": "routing_card",
            "id": _new_id("rc"),
            "time": _iso_now(),
            "task": session_id,
            "project": project,
            "input": inp[:120] if isinstance(inp, str) else str(inp)[:120],
            "size": 0,
            "kind": kind,
            "privacy_class": privacy_class,
            "class_source": class_source,
            "held": {},
            "destinations": ["cloud:anthropic"],
            "places": 1,
            "action": "send",
            "owner": owner,
            "rung": 3,
            "confidence": confidence,
            "tokens_in": None,
            "tokens_out": None,
            "cost": None,
            "build_card": None,
            "note": note,
            "authority": "unknown",
            "purpose": "",
            "derived_from": [],
            "source": "hook",
            "verification": "verified",
            "payload_hash": None,
            "route_decision": None,
        }

        # v0.2 item 1: test/build/outcome on Bash cards
        # v0.5: PowerShell treated identically to Bash
        if tool_name in ("Bash", "PowerShell") and event in ("PostToolUse", "PostToolUseFailure"):
            cmd = ""
            if isinstance(tool_input, dict):
                cmd = tool_input.get("command", "")
            elif isinstance(tool_input, str):
                cmd = tool_input
            first_token = _bash_first_token(cmd)
            card["test"] = _is_test_command(cmd, first_token)
            card["build"] = _is_build_command(cmd, first_token)
            # tool_response for outcome
            tool_response = payload.get("tool_response", {})
            if not isinstance(tool_response, dict):
                tool_response = {}
            card["outcome"] = _bash_outcome(event, tool_response)

        # Forbidden-key check on the card
        if _has_forbidden_keys(card):
            _log_error(dir_path, "forbidden_key")
            sys.exit(0)

        # Write to day file
        day_file = os.path.join(dir_path, "%s.jsonl" % _today())
        try:
            os.makedirs(dir_path, exist_ok=True)
            os.chmod(dir_path, 0o700)
        except OSError:
            pass

        line = json.dumps(card, ensure_ascii=False) + "\n"
        try:
            fd = os.open(day_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        except OSError:
            _log_error(dir_path, "write_failed")
            sys.exit(0)
        try:
            data = line.encode("utf-8")
            while data:
                n = os.write(fd, data)
                data = data[n:]
        finally:
            os.close(fd)

        # --- v0.3: update race-free marker state (item 1) ---
        # Only for valid session ids (item 2)
        if valid_session:
            # Edit/Write/NotebookEdit → touch "edit" marker
            if tool_name in ("Edit", "Write", "NotebookEdit"):
                _touch_marker(dir_path, session_id, _MARKER_EDIT)

            # Bash/PowerShell with test:true → touch "test_ok" or "test_failed" marker
            elif tool_name in ("Bash", "PowerShell") and card.get("test"):
                outcome = card.get("outcome", "unknown")
                if outcome == "ok":
                    _touch_marker(dir_path, session_id, _MARKER_TEST_OK)
                elif outcome == "failed":
                    _touch_marker(dir_path, session_id, _MARKER_TEST_FAILED)
                # "unknown" outcome: don't touch either marker

            # UserPromptSubmit → touch "prompt" marker
            elif event == "UserPromptSubmit":
                _touch_marker(dir_path, session_id, _MARKER_PROMPT)

    except Exception as _exc:
        # Last-resort catch-all: code only, never str(e)
        try:
            exc_name = type(_exc).__name__
            _log_error(_know_dir(), "unhandled:" + exc_name)
        except Exception:
            pass
    finally:
        sys.exit(0)


if __name__ == "__main__":
    main()
