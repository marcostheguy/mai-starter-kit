"""Keys stay with the user. Order: environment variable, then the OS store. Never a file in the kit or vault."""
import os
import re
import shutil
import subprocess
import sys


def env_name(name):
    return re.sub(r"[^A-Za-z0-9]", "_", name).upper() + "_API_KEY"


def get_secret(name):
    for var in (env_name(name), name.upper()):
        if os.environ.get(var):
            return os.environ[var]
    try:
        if sys.platform == "darwin" and shutil.which("security"):
            r = subprocess.run(["security", "find-generic-password", "-s", name, "-w"],
                               capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        if sys.platform.startswith("linux") and shutil.which("secret-tool"):
            r = subprocess.run(["secret-tool", "lookup", "service", name], capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
    except Exception:
        pass
    return None  # Windows: use the environment variable (see docs/INSTALL.md)


def how_to_set(name):
    return ("set the environment variable %s (Windows: setx %s \"<key>\"), or on a Mac: "
            "security add-generic-password -s %s -a \"$USER\" -w <key>") % (env_name(name), env_name(name), name)
