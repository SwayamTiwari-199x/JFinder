import socket
import sys

from jfinder.__main__ import pick_port, seed_path


def test_pick_port_returns_a_free_port():
    p = pick_port()
    with socket.socket() as s:
        s.bind(("127.0.0.1", p))


def test_app_dir_points_at_the_repo_when_running_from_source():
    from jfinder.__main__ import app_dir

    assert (app_dir() / "jfinder" / "app.py").exists()


def test_seed_path_falls_back_to_the_bundle_dir(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "companies.seed.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)

    assert seed_path(tmp_path) == bundle / "companies.seed.toml"


def test_seed_path_prefers_a_copy_next_to_the_exe(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "companies.seed.toml").write_text("", encoding="utf-8")
    (tmp_path / "companies.seed.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)

    assert seed_path(tmp_path) == tmp_path / "companies.seed.toml"
