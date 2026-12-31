import sys
from unittest.mock import patch

from stocksoon.__main__ import dashboard_port, main
from stocksoon.settings import ROOT


def test_dashboard_port(monkeypatch):
    monkeypatch.delenv("UI_PORT", raising=False)
    with patch("stocksoon.__main__.socket.socket") as socket:
        probe = socket.return_value.__enter__.return_value
        probe.bind.side_effect = [None, PermissionError(), None]
        assert dashboard_port() == "8501"
        assert dashboard_port() == "8601"
        monkeypatch.setenv("UI_PORT", "9100")
        assert dashboard_port() == "9100"


def test_commands(monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["stocksoon", *args])
        main()
        return capsys.readouterr().out

    run("generate-data", "--days", "185", "--stores", "1", "--products", "2")
    key = run("prepare-data").strip()
    assert "completed" in run("train", "--dataset", key, "--models", "naive", "mean")
    assert "wape" in run("evaluate")
    assert "forecast" in run("forecast", "--horizon", "14")
    assert "inventory" in run("inventory")
    assert "drift" in run("monitor")
    assert next(ROOT.glob("inventory-*.csv")).exists()
