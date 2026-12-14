"""Social listening de la marca y competidores vía Google News RSS (edición Argentina, sin credenciales).
Cubre medios, blogs y notas indexadas. NO cubre comentarios de Instagram/TikTok ni reseñas privadas.
La edición AR prioriza Argentina pero no lo garantiza: el dashboard lo rotula así."""
import csv, re, xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import quote

import requests
import yaml

from ..models import CollectResult, norm
from .base import Collector, CollectorError

FIELDS = ["link", "date", "group", "query", "source", "title", "sentiment"]
POS = {"recomiendo", "excelente", "genial", "me encanta", "encanta", "buenisimo", "mejor", "hidrata", "resultados", "funciona",
       "calidad", "premio", "lanzamiento", "novedad", "suave", "efectivo", "amo", "favorito", "innovacion", "confianza"}
NEG = {"malo", "horrible", "alergia", "irrita", "irritacion", "queja", "denuncia", "no funciona", "decepcion", "decepcionante",
       "estafa", "caro", "falso", "retiro", "prohibe", "prohibido", "anmat", "intoxicacion", "reclamo", "engano", "peor"}


def sentiment(text):
    t = " " + norm(text) + " "
    p = sum(1 for w in POS if f" {w}" in t)
    n = sum(1 for w in NEG if f" {w}" in t)
    return "positivo" if p > n else "negativo" if n > p else "neutral"


def _queries(cfg):
    li = cfg.get("listening", {})
    out = [(q, "own") for q in li.get("own", [])]
    try:
        brands = yaml.safe_load(open("config/competitors.yaml", encoding="utf-8")).get("brands", [])
    except Exception:
        brands = []
    out += [(f'{b["name"]} skincare', "competitor") for b in brands]
    return out


def _fetch(q, days):
    url = f"https://news.google.com/rss/search?q={quote(q + f' when:{days}d')}&hl=es-419&gl=AR&ceid=AR:es-419"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    for it in ET.fromstring(r.content).iter("item"):
        title = unescape((it.findtext("title") or "").strip())
        src = it.find("source")
        desc = re.sub(r"<[^>]+>", " ", unescape(it.findtext("description") or ""))
        try:
            d = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc).date().isoformat()
        except Exception:
            continue
        yield {"link": (it.findtext("link") or "").strip(), "date": d, "title": title,
               "source": (src.text if src is not None else ""), "text": f"{title} {desc}"}


def _load(path):
    if not Path(path).exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["link"]: r for r in csv.DictReader(f)}


class BrandListening(Collector):
    key = "brand_listening"
    name = "google_news"
    cadences = ("daily",)

    def run(self, today):
        path = Path(self.cfg["data_dir"]) / "mentions.csv"
        rows, new, fails, qs = _load(path), 0, 0, _queries(self.cfg)
        if self.limit:
            qs = qs[: self.limit]
        res = CollectResult()
        for q, group in qs:
            try:
                for m in _fetch(q, self.opts.get("days", 30)):
                    if m["link"] and m["link"] not in rows:
                        rows[m["link"]] = {"link": m["link"], "date": m["date"], "group": group, "query": q,
                                           "source": m["source"], "title": m["title"], "sentiment": sentiment(m["text"])}
                        new += 1
            except Exception as e:
                fails += 1
                res.notes.append(f"{q}: {str(e)[:70]}")
            self.sleep(1.0)
        if fails == len(qs):
            raise CollectorError("Google News no respondió en ninguna consulta")
        res.partial = fails > 0
        if not self.limit:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(sorted(rows.values(), key=lambda r: r["date"]))
        res.notes.append(f"menciones nuevas: {new}")
        return res


def summarize(data_dir, today=None):
    today = today or date.today()
    rows = list(_load(Path(data_dir) / "mentions.csv").values())
    if not rows:
        return {"available": False}
    since = (today - timedelta(days=30)).isoformat()
    own = [r for r in rows if r["group"] == "own"]
    own30 = [r for r in own if r["date"] >= since]
    weeks = {}
    for r in own:
        d = date.fromisoformat(r["date"])
        k = (d - timedelta(days=d.weekday())).isoformat()
        w = weeks.setdefault(k, {"positivo": 0, "neutral": 0, "negativo": 0})
        w[r["sentiment"]] += 1
    sov = {}
    for r in rows:
        if r["date"] >= since:
            b = "Caviahue" if r["group"] == "own" else r["query"].replace(" skincare", "")
            sov[b] = sov.get(b, 0) + 1
    return {"available": True, "n_total": len(own), "n_30d": len(own30),
            "sent_30d": {s: sum(1 for r in own30 if r["sentiment"] == s) for s in ("positivo", "neutral", "negativo")},
            "weekly": [{"week": k, **v} for k, v in sorted(weeks.items())][-12:], "share_of_voice_30d": sov,
            "latest": sorted(own, key=lambda r: r["date"], reverse=True)[:25]}
