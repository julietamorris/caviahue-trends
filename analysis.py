"""Une datos + catálogo + keywords: calcula métricas, score, tipo de tendencia y recomendaciones."""
from collections import defaultdict
from datetime import date, datetime, timezone
import yaml

from . import metrics, scoring
from .catalog import match_products
from .discovery import Discovery
from .models import norm
from .recommend import recommend

GROWTH_PRIORITY = ("interest_index", "search_volume", "social_popularity", "engagement", "social_mentions")


def load_universe(cfg_dir, data_dir, cfg):
    kws = yaml.safe_load(open(f"{cfg_dir}/keywords.yaml", encoding="utf-8"))["keywords"]
    out = [dict(k) for k in kws]
    known = {norm(k["t"]) for k in out}
    d = cfg["discovery"]
    for r in Discovery(data_dir).promoted(d["min_sightings"], d["min_days"]):
        if norm(r["term"]) not in known:
            out.append({"t": r["term"], "c": "F", "r": d["default_relevance"], "i": "i",
                        "discovered": True, "first_seen": r["first_seen"]})
    return out


def _confidence(source, n, cfg):
    base = cfg["confidence"].get(source.split(":")[-1], 0.4)
    val = base * (0.5 + 0.5 * min(1.0, n / 12.0))
    label = "alta" if val >= 0.7 else "media" if val >= 0.45 else "baja"
    return round(val, 2), label


def analyze(rows, universe, products, cfg, playbook, today=None):
    today = today or date.today()
    idx = {norm(k["t"]): k for k in universe}
    series = defaultdict(lambda: defaultdict(list))
    meta, first_date = {}, {}
    for r in rows:
        k = norm(r["keyword"])
        if k not in idx:
            continue
        key = (r["source"], r["metric_type"], r["geo"])
        series[k][key].append((r["date"], r["value"]))
        meta[(k,) + key] = r["unit"]
        first_date[k] = min(first_date.get(k, r["date"]), r["date"])
    is_demo = any(s[0].startswith("demo:") for ks in series.values() for s in ks)
    records = []
    for k, entry in idx.items():
        prods = match_products(entry, products)
        if entry.get("l"):  # producto en lanzamiento que todavía no figura en el catálogo exportado
            prods = [{"handle": None, "title": entry["l"]}] + prods[:3]
        rec = {"keyword": entry["t"], "category": entry["c"], "relevance": entry["r"],
               "intent": entry.get("i", "i"), "priority": bool(entry.get("p")),
               "discovered": bool(entry.get("discovered")),
               "products": [{"handle": p["handle"], "title": p["title"]} for p in prods], "series": []}
        comp = {}
        for (src, mt, geo), pts in series.get(k, {}).items():
            g = metrics.compute(pts, today)
            if not g:
                continue
            conf, label = _confidence(src, g["n_points"], cfg)
            hist = [(d.isoformat(), round(v, 2)) for d, v in metrics.prepare(pts)][-130:]
            rec["series"].append({"_hist": hist, "source": src, "metric_type": mt, "geo": geo, "unit": meta.get((k, src, mt, geo), ""),
                                  "used_in_score": geo == "AR", "confidence": conf, "confidence_label": label, **g})
        ar = [s for s in rec["series"] if s["geo"] == "AR"]
        if not ar:
            for s_ in rec["series"]:
                s_.pop("_hist", None)
            rec.update(status="sin_datos", score=None, trend_type="sin_datos",
                       opportunity=scoring.opportunity_level(entry["r"], len(prods)), recs={})
            records.append(rec)
            continue
        prim = None
        for mt in GROWTH_PRIORITY:
            c = [s for s in ar if s["metric_type"] == mt and (s["mom"] is not None or s["g90"] is not None)]
            if c:
                prim = max(c, key=lambda s: s["n_points"])
                break
        prim = prim or ar[0]
        rec["history"] = prim["_hist"]
        for s_ in rec["series"]:
            s_.pop("_hist", None)
        vol = next((s for s in ar if s["metric_type"] == "search_volume"), None)
        idxs = next((s for s in ar if s["metric_type"] == "interest_index"), None)
        cmp_ = next((s for s in ar if s["metric_type"] == "competition_index"), None)
        shape = idxs or prim
        first_days = (today - date.fromisoformat(entry.get("first_seen") or first_date[k])).days
        trend = scoring.classify(prim["mom"], prim["g90"], shape.get("spike_ratio"), shape.get("persistence"),
                                 vol["latest"] if vol else None, idxs["latest"] if idxs else None, cfg["thresholds"])
        comp = {"growth": scoring.growth_component(prim["mom"], prim["g90"]),
                "volume": scoring.volume_component(vol["latest"] if vol else None, idxs["latest"] if idxs else None),
                "relevance": entry["r"],
                "commercial": scoring.commercial_component(len(prods), entry.get("i", "i")),
                "novelty": scoring.novelty_component(first_days, bool(entry.get("discovered"))),
                "persistence": shape["persistence"] if shape.get("persistence") is not None else 0.3,
                "saturation": (cmp_["latest"] / 100.0) if cmp_ else 0.5}
        sc = scoring.score(comp, cfg["scoring_weights"])
        opp = scoring.opportunity_level(entry["r"], len(prods))
        rec.update(status="ok", score=sc, components={a: round(b, 3) for a, b in comp.items()},
                   trend_type=trend, opportunity=opp, basis=f'{prim["source"]} · {prim["metric_type"]}',
                   growth={"mom": prim["mom"], "g90": prim["g90"], "yoy": prim["yoy"]},
                   volume=vol["latest"] if vol else None, index_latest=idxs["latest"] if idxs else None,
                   evolution_12m=prim["evolution_12m"], seasonality=(idxs or prim)["seasonality"],
                   confidence=prim["confidence_label"], last_update=max(s["last_date"] for s in ar),
                   n_points=prim["n_points"], recs=recommend(entry, prods, playbook, trend))
        records.append(rec)
    records.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0)))
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "as_of": today.isoformat(),
            "is_demo": is_demo, "geo": "AR", "records": records,
            "weights": cfg["scoring_weights"], "n_keywords": len(records),
            "n_with_data": sum(1 for r in records if r["status"] == "ok")}
