"""Orbit desktop launcher: a local server plus a native window around the Mark 3 UI.

    python -m desktop.app                 # native window
    python -m desktop.app --browser       # open in your normal browser instead (e.g. WSL without a GUI)
    python -m desktop.app --profile "Chronic Procrastinator"
Run it from the folder that contains desktop/, intelligence/, optimizer/, shared/ and mark3/.
"""
from __future__ import annotations

import argparse
import logging
import secrets
import shutil
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))   # _MEIPASS when packaged
sys.path.insert(0, str(ROOT))

from platformdirs import user_data_dir

from desktop.planning import Services
from desktop.server import OrbitServer
from desktop.store import Store

log = logging.getLogger("orbit")
DATA_DIR = Path(user_data_dir("Orbit", "Procrastinauts"))


class Api:
    """Methods the page can call as window.pywebview.api.<name>()."""

    def save_file(self, name: str, text: str):
        import webview
        kind = webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG
        chosen = webview.windows[0].create_file_dialog(kind, save_filename=Path(name).name)
        if not chosen:
            return None
        path = Path(chosen if isinstance(chosen, str) else chosen[0])
        path.write_text(text, encoding="utf-8-sig", newline="")      # BOM so Excel reads UTF-8 correctly
        return str(path)


def use_writable_model_stash() -> None:
    """A packaged app's bundle is read-only, so approved models are kept in the user's data folder."""
    if not getattr(sys, "frozen", False):
        return
    try:
        import intelligence.service as service
        trainer = sys.modules[service.artifact_path.__module__]
        target = DATA_DIR / "model_stash"
        if not target.exists() and trainer.MODEL_STASH.exists():
            shutil.copytree(trainer.MODEL_STASH, target)
        trainer.MODEL_STASH = target
    except Exception:
        log.exception("Could not relocate the model stash")


def main() -> None:
    ap = argparse.ArgumentParser(description="Orbit desktop")
    ap.add_argument("--browser", action="store_true", help="open in the default browser instead of a native window")
    ap.add_argument("--profile", help="procrastination profile for planning, e.g. Student")
    ap.add_argument("--ui-dir", default=str(ROOT / "mark3"), help="folder with index.html")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not (Path(args.ui_dir) / "index.html").exists():
        sys.exit(f"index.html not found in {args.ui_dir}. Use --ui-dir to point at the Mark 3 folder.")

    use_writable_model_stash()
    store = Store(DATA_DIR / "orbit.sqlite3")
    if args.profile:
        store.set("profile", args.profile)
    services = Services(store)

    token = secrets.token_urlsafe(32)
    server = OrbitServer(0, token=token, ui_dir=args.ui_dir, store=store, plan_fn=services.plan)
    url = f"http://127.0.0.1:{server.server_address[1]}/?t={token}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=services.warm_up, daemon=True).start()
    log.info("Data folder: %s", DATA_DIR)

    try:
        if args.browser:
            print(f"Orbit is running. Opening {url}\nPress Ctrl+C to stop.")
            webbrowser.open(url)
            threading.Event().wait()
        else:
            import webview
            webview.create_window("Orbit", url, width=1280, height=840, min_size=(960, 640), js_api=Api())
            webview.start(private_mode=False, storage_path=str(DATA_DIR / "webview"), debug=args.debug)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
