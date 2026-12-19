"""HGX Arcade desktop launcher: run your own table, play sats first.

Bundled by PyInstaller into the Windows EXE / macOS / Linux binaries.
Defaults are safe: play sats only, real sats OFF, no dealer-node
requirement, data in a per-user folder. Point it at your own Core/LND/
LNbits with environment variables (see docs/SELF-HOST.md) to run a
real dealer table. Self-sovereign degeneracy: the house is you.
"""
import os
import sys
import threading
import webbrowser
from pathlib import Path


def bundle_dir():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def main():
    base = bundle_dir()
    home = Path.home() / ".hgx-arcade"
    (home / "data").mkdir(parents=True, exist_ok=True)
    (home / "config").mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("PORT", "2121")
    os.environ.setdefault("BIND_HOST", "127.0.0.1")
    os.environ.setdefault("DATA_DIR", str(home / "data"))
    os.environ.setdefault("CASHIER_CONFIG", str(home / "config" / "cashier.json"))
    os.environ.setdefault("STATIC_INDEX", str(base / "index.html"))
    os.environ.setdefault("STATIC_LOBBY", str(base / "lobby.html"))
    os.environ.setdefault("STATIC_GUI", str(base / "gui.html"))
    os.environ.setdefault("ALLOW_REAL_SATS", "0")
    os.environ.setdefault("REQUIRE_DEALER_NODE", "0")
    os.environ.setdefault("LNBITS_MOCK", "1")
    sys.path.insert(0, str(base))
    port = os.environ["PORT"]
    print(f"HGX Arcade: http://127.0.0.1:{port}/  (lobby)  "
          f"http://127.0.0.1:{port}/blackjack?solo=1  (solo)")
    print("Play sats only. Real sats locked. Ctrl+C to stop.")
    if os.environ.get("HGX_NO_BROWSER") != "1":
        threading.Timer(1.2, webbrowser.open,
                        args=(f"http://127.0.0.1:{port}/",)).start()
    import server
    server.main()


if __name__ == "__main__":
    main()
