from __future__ import annotations

import shutil
import socket
import sys
import threading
import webbrowser
from pathlib import Path


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def seed_path(base: Path) -> Path:
    local = base / "companies.seed.toml"
    # Frozen onedir builds put data files in _internal/, not next to the exe.
    return local if local.exists() else Path(getattr(sys, "_MEIPASS", base)) / "companies.seed.toml"


def pick_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    from jfinder.app import create_app

    base = app_dir()
    companies = base / "companies.toml"
    seed = seed_path(base)
    if not companies.exists() and seed.exists():
        shutil.copy(seed, companies)

    app = create_app(base / "jfinder.db", base / "config.toml", companies)
    port = pick_port()
    threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
