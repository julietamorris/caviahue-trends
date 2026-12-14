"""Registro de ejecuciones y salud de las fuentes."""
import csv
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

FIELDS = ["ts", "run_id", "kind", "source", "status", "rows", "seconds", "message"]


class RunLog:
    def __init__(self, root):
        self.path = Path(root) / "runs.csv"
        self.run_id = uuid.uuid4().hex[:8]

    def add(self, kind, source, status, rows=0, seconds=0.0, message=""):
        new = not self.path.exists()
        with self.path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new:
                w.writeheader()
            w.writerow({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "run_id": self.run_id, "kind": kind, "source": source, "status": status,
                        "rows": rows, "seconds": round(seconds, 1), "message": message[:300]})

    def entries(self):
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def health(self, stale_days=3):
        """Estado por fuente: último ok, último intento, días sin éxito."""
        now = datetime.now(timezone.utc)
        by = {}
        for e in self.entries():
            if e["kind"] != "collect":
                continue
            s = by.setdefault(e["source"], {"last_ok": None, "last_try": None, "last_status": None, "last_msg": ""})
            ts = datetime.fromisoformat(e["ts"])
            if s["last_try"] is None or ts >= s["last_try"]:
                s.update(last_try=ts, last_status=e["status"], last_msg=e["message"])
            if e["status"] in ("ok", "partial") and (s["last_ok"] is None or ts >= s["last_ok"]):
                s["last_ok"] = ts
        out = {}
        for src, s in by.items():
            days = (now - s["last_ok"]).days if s["last_ok"] else None
            out[src] = {"last_ok": s["last_ok"].isoformat() if s["last_ok"] else None,
                        "last_status": s["last_status"], "last_message": s["last_msg"],
                        "days_since_ok": days,
                        "stale": days is None or days >= stale_days}
        return out
