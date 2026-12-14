"""Descubrimiento automático de keywords (categoría F). Un término nuevo se suma al
universo solo si pasa un filtro de léxico skincare y se repite en varias corridas/días."""
import csv
from datetime import date
from pathlib import Path
from .models import norm

LEXICON = ("piel", "skin", "serum", "crema", "facial", "rostro", "protector", "solar", "hidrat", "arruga",
           "mancha", "acne", "poro", "ojera", "rutina", "limpi", "micelar", "bruma", "tonico", "retin",
           "vitamina", "hialuron", "niacin", "peptid", "colageno", "ceramid", "centella", "termal",
           "antiage", "antiedad", "lifting", "glow", "barrera", "dermo", "cosmetic", "mascarilla",
           "exfol", "spf", "fps", "fango", "pdrn", "bakuchiol", "azelaic", "salicil")
FIELDS = ["term", "first_seen", "last_seen", "sightings", "days", "sources", "signal"]


def is_relevant(term):
    t = norm(term)
    return 3 <= len(t) <= 60 and any(w in t for w in LEXICON)


class Discovery:
    def __init__(self, root):
        self.path = Path(root) / "discovered.csv"

    def load(self):
        out = {}
        if self.path.exists():
            with self.path.open(newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    r["sightings"], r["days"] = int(r["sightings"]), int(r["days"])
                    out[r["term"]] = r
        return out

    def record(self, items, known_terms, today=None):
        """items: [(term, source, signal)]. Ignora términos ya monitoreados o irrelevantes."""
        today = today or date.today().isoformat()
        known = {norm(k) for k in known_terms}
        rows = self.load()
        added = 0
        for term, source, signal in items:
            t = term.strip().lower()
            if norm(t) in known or not is_relevant(t):
                continue
            r = rows.get(t)
            if r is None:
                rows[t] = {"term": t, "first_seen": today, "last_seen": today, "sightings": 1, "days": 1,
                           "sources": source, "signal": str(signal)}
                added += 1
            else:
                if r["last_seen"] != today:
                    r["days"] += 1
                r["last_seen"], r["sightings"] = today, r["sightings"] + 1
                srcs = set(r["sources"].split("|")) | {source}
                r["sources"], r["signal"] = "|".join(sorted(srcs)), str(signal)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for r in sorted(rows.values(), key=lambda x: x["term"]):
                w.writerow(r)
        return added

    def promoted(self, min_sightings, min_days):
        return [r for r in self.load().values() if r["sightings"] >= min_sightings and r["days"] >= min_days]
