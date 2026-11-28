"""Verify the frozen build end to end.

Copies dist/JFinder to a temp dir, launches it, seeds a profile, triggers a
refresh, and checks the refresh actually fetched postings. This is how J-002 and
J-003 were found: unit tests pass while the frozen app is broken.

    .venv\\Scripts\\python.exe scripts\\exe_smoke.py

Exits 0 on pass, 1 on failure. Needs a prior `pyinstaller --noconfirm jfinder.spec`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "dist" / "JFinder"


def listening_ports() -> set[int]:
    out = subprocess.run(
        ["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, check=False
    ).stdout
    ports = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[3] == "LISTENING" and parts[1].startswith("127.0.0.1:"):
            try:
                ports.add(int(parts[1].rsplit(":", 1)[1]))
            except ValueError:
                pass
    return ports


def main() -> int:
    if not (SRC / "JFinder.exe").exists():
        print(f"FAIL: no build at {SRC}. Run: pyinstaller --noconfirm jfinder.spec")
        return 1

    work = Path(tempfile.mkdtemp(prefix="jf_smoke_"))
    shutil.copytree(SRC, work / "JFinder")
    work = work / "JFinder"
    for leftover in ("jfinder.db", "config.toml", "companies.toml"):
        (work / leftover).unlink(missing_ok=True)

    print("fresh install, companies.toml exists:", (work / "companies.toml").exists())

    before = listening_ports()
    proc = subprocess.Popen(
        [str(work / "JFinder.exe")],
        cwd=str(work),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    port = None
    for _ in range(40):
        time.sleep(0.5)
        new = listening_ports() - before
        if new:
            port = max(new)
            break

    ok = True
    try:
        seeded = work / "companies.toml"
        print("companies.toml created next to exe:", seeded.exists())
        if not seeded.exists():
            ok = False
        else:
            text = seeded.read_text(encoding="utf-8")
            shipped = (SRC / "_internal" / "companies.seed.toml").read_text(encoding="utf-8")
            print("  boards:", text.count("[["), "| identical to bundled seed:", text == shipped)

        if port is None:
            print("FAIL: no listening port found")
            return 1

        base = f"http://127.0.0.1:{port}"
        with httpx.Client(timeout=60, follow_redirects=True) as http:
            home = http.get(base + "/")
            print("GET / ->", home.status_code, "(redirects to /profile when empty)")
            http.post(
                base + "/profile",
                data={
                    "name": "Smoke",
                    "degree": "BVOC",
                    "specialisation": "AIDS",
                    "year_of_study": "2",
                    "graduation_year": "2028",
                    "city": "mumbai",
                    "remote_ok": "on",
                    "skills": "python sql",
                },
            )
            print("POST /refresh ->", http.post(base + "/refresh").status_code)

            summary = None
            for _ in range(90):
                time.sleep(2)
                page = http.get(base + "/").text
                match = re.search(
                    r"Last refresh: (\d+) postings fetched, (\d+) new, (\d+) sources failed", page
                )
                if match:
                    summary = tuple(int(x) for x in match.groups())
                    break

        if summary:
            print(f"refresh: {summary[0]} fetched, {summary[1]} new, {summary[2]} failed")
            ok = summary[0] > 0 and summary[2] == 0
        else:
            print("FAIL: refresh never reported a result")
            ok = False
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(work.parent, ignore_errors=True)

    print("\nSMOKE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
