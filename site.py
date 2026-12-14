"""Arma el dashboard: un único HTML autosuficiente (datos embebidos, sin CDN), apto para abrir offline o adjuntar al mail."""
import json
from pathlib import Path


def build(site_dir):
    data = Path(site_dir, "data.json").read_text(encoding="utf-8").replace("</", "<\\/")
    tpl = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    out = Path(site_dir, "index.html")
    out.write_text(tpl.replace("__DATA__", data), encoding="utf-8")
    return out
