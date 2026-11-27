import socket

from jfinder.__main__ import pick_port


def test_pick_port_returns_a_free_port():
    p = pick_port()
    with socket.socket() as s:
        s.bind(("127.0.0.1", p))


def test_app_dir_points_at_the_repo_when_running_from_source():
    from jfinder.__main__ import app_dir

    assert (app_dir() / "jfinder" / "app.py").exists()
