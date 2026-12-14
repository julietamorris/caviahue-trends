"""Alertas extraordinarias: pocas, de alto valor y con enfriamiento por keyword."""
import csv
from datetime import date, timedelta
from pathlib import Path

FIELDS = ["date", "keyword", "score", "trend_type", "growth_mom"]


def _load(path):
    if not Path(path).exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def select_alerts(records, cfg, path, today=None):
    today = today or date.today()
    a = cfg["alerts"]
    hist = _load(path)
    week_ago = (today - timedelta(days=7)).isoformat()
    sent_week = sum(1 for h in hist if h["date"] > week_ago)
    quota = max(0, a["max_per_week"] - sent_week)
    cool = (today - timedelta(days=a["cooldown_days"])).isoformat()
    recent = {h["keyword"] for h in hist if h["date"] > cool}
    out = []
    for r in records:
        if len(out) >= quota:
            break
        if r.get("status") != "ok" or r["keyword"] in recent:
            continue
        mom = (r.get("growth") or {}).get("mom")
        if r["opportunity"] == "alta" and r["score"] >= a["min_score"] and mom is not None \
                and mom >= a["min_growth_pct"] and r["trend_type"] in a["allowed_types"] \
                and r.get("n_points", 0) >= cfg["thresholds"]["min_points_for_alert"] and r["confidence"] != "baja":
            out.append(r)
    return out


def record_alerts(recs, path, today=None):
    today = (today or date.today()).isoformat()
    new = not Path(path).exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for r in recs:
            w.writerow({"date": today, "keyword": r["keyword"], "score": r["score"],
                        "trend_type": r["trend_type"], "growth_mom": round(r["growth"]["mom"], 1)})


def history(path):
    return _load(path)
