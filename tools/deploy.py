"""Read-only by default. --install registers the local marketplace, plugin and login shortcut."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/codex-plus"
MARKET = "codexplus-local"
KEY = "codex-plus@" + MARKET
VERSION = "0.18.6"
HOME = Path.home() / ".codex"


def require(ok, why):
    if not ok:
        raise SystemExit(why)


def verify(folder):
    files = json.loads((PLUGIN / "inventory.json").read_text("utf8"))
    for name, expected in files.items():
        file = folder / name
        require(file.resolve().is_relative_to(folder.resolve()) and file.is_file()
                and hashlib.sha256(file.read_bytes()).hexdigest() == expected,
                "Missing or modified file: " + name)
    print("Verified", len(files), "files in", folder)


def configuration():
    file = HOME / "config.toml"
    return tomllib.loads(file.read_text("utf-8-sig")) if file.exists() else {}


def main():
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--install", action="store_true",
        help="Install for this user, including a CodexPlus.lnk sign-in shortcut")
    action.add_argument("--verify-only", action="store_true", help="Check distribution files only")
    args = parser.parse_args()
    verify(PLUGIN)
    if args.verify_only:
        return
    require(os.name == "nt", "Windows is required.")
    require(Path(os.environ.get("CODEX_HOME") or HOME).resolve() == HOME.resolve(),
            "Non-default CODEX_HOME. Run this outside the client in a standard user shell.")
    for key, child in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
        require(Path(os.environ[key]) == Path.home() / "AppData" / child, "Unsupported " + key)
    require(sys.prefix == sys.base_prefix and Path(sys.executable).with_name("pythonw.exe").is_file(),
            "Use a standard Python installation with pythonw.exe, outside a venv.")
    require((PLUGIN / "portable.zip").is_file() or (shutil.which("python") and Path(shutil.which("python")).samefile(sys.executable)),
            "python on PATH must match this interpreter.")
    sys.path.insert(0, str(PLUGIN / "runtime/p9"))
    try:
        import runtime99
        import win32job
        from playwright.sync_api import sync_playwright
        from websockets.sync.server import serve
    except ImportError as exc:
        raise SystemExit("Check requirements.txt and your Python environment: " + str(exc))
    try:
        app = runtime99.discover()
    except runtime99.compat186.Incompatible as e:
        raise SystemExit(str(e))
    exe = app / "resources/codex.exe"
    print("Windows Desktop", runtime99.VERSION, runtime99.LEVEL, "and Python dependencies found")
    cfg = configuration()
    require(not cfg.get("sqlite_home") or Path(cfg["sqlite_home"]).resolve() == HOME.resolve(),
            "Unsupported sqlite_home.")
    require(cfg.get("mcp_servers", {}).get("c1_sessions", {}).get("enabled") is not False,
            "c1_sessions is disabled. Keeping your setting.")
    enabled = cfg.get("plugins", {}).get(KEY, {}).get("enabled")
    print("Plugin enabled:", enabled is True)
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\OpenAI.Codex_2p2nqsd0c76g0\App') as key:
            state = winreg.QueryValueEx(key, 'State')[0]
        if state in (2,4):
            print("WARNING: ChatGPT startup appears enabled. If it starts first, Codex+ skips launch.")
    except OSError:
        print("Check Windows Startup Apps for ChatGPT. If ChatGPT starts first, Codex+ skips launch.")
    if not args.install:
        print("Read-only check complete. No changes made.")
        return
    require(enabled is not False, "Plugin disabled. Re-enable it in the UI if desired.")
    def cli(*items):
        subprocess.run([str(exe), "plugin", *items], check=True, cwd=ROOT, timeout=60)
    cache = HOME / "plugins/cache" / MARKET / "codex-plus" / VERSION
    require(not enabled or cache.is_dir(),
            "Another release is installed. Disconnect it and remove its marketplace before switching.")
    if not enabled:
        old = cfg.get("marketplaces", {}).get(MARKET)
        if old is None:
            cli("marketplace", "add", str(ROOT))
        else:
            source = Path(old.get("source", ""))
            require(old.get("source_type") == "local" and source.is_dir() and source.samefile(ROOT),
                    "This marketplace name is already registered. Check the source in the Plugins page.")
        cli("add", KEY)
    verify(cache)
    # Trigger the same public MCP initialization used by the Plugins page.
    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                          "clientInfo": {"name": "codexplus-deploy", "version": VERSION}}}
    status = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
              "params": {"name": "login_status", "arguments": {}}}
    payload = [request, {"jsonrpc":"2.0","method":"notifications/initialized"}, status]
    output = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(cache / "setup185.py")],
        input="".join(json.dumps(p)+"\n" for p in payload), capture_output=True, text=True,
        check=True, timeout=35)
    result = json.loads(json.loads(output.stdout.splitlines()[-1])["result"]["content"][0]["text"])
    require(result["setup"] in ("ready", "installed") and result["shortcut"],
            "Plugin present but sign-in setup was not confirmed: " + result["setup"])
    print("Installed", KEY, VERSION, "and verified the CodexPlus sign-in shortcut. No restart requested.")


if __name__ == "__main__":
    main()
