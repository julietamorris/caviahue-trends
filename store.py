"""Almacenamiento en CSV particionado por mes (apto para git). Upsert por clave
única: la misma (fecha, fuente, keyword, métrica, geo) se actualiza, nunca se duplica."""
import csv
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ["date", "source", "keyword", "metric_type", "geo", "value", "unit", "note", "fetched_at"]
KEY = ("date", "source", "keyword", "metric_type", "geo")


class Store:
    def __init__(self, root):
        self.root = Path(root)
        (self.root / "obs").mkdir(parents=True, exist_ok=True)

    def _path(self, month):
        return self.root / "obs" / f"{month}.csv"

    def _load(self, month):
        p = self._path(month)
        out = {}
        if p.exists():
            with p.open(newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    out[tuple(r[k] for k in KEY)] = r
        return out

    def upsert(self, observations, fetched_at=None):
        """Devuelve (nuevas, actualizadas, sin_cambios)."""
        fetched_at = fetched_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
        by_month = {}
        for o in observations:
            by_month.setdefault(o.date[:7], []).append(o)
        new = upd = same = 0
        for month, obs in by_month.items():
            rows = self._load(month)
            for o in obs:
                row = {"date": o.date, "source": o.source, "keyword": o.keyword,
                       "metric_type": o.metric_type, "geo": o.geo, "value": repr(o.value),
                       "unit": o.unit, "note": o.note, "fetched_at": fetched_at}
                k = o.key()
                if k not in rows:
                    new += 1
                elif float(rows[k]["value"]) != o.value:
                    upd += 1
                else:
                    same += 1
                    continue
                rows[k] = row
            with self._path(month).open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                for k in sorted(rows):
                    w.writerow(rows[k])
        return new, upd, same

    def rows(self, since=None):
        """Todas las filas (value como float), opcionalmente desde 'YYYY-MM-DD'."""
        out = []
        for p in sorted((self.root / "obs").glob("*.csv")):
            if since and p.stem < since[:7]:
                continue
            with p.open(newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if since and r["date"] < since:
                        continue
                    r["value"] = float(r["value"])
                    out.append(r)
        return out
