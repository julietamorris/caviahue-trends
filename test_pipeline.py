import sys, pathlib, json
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import os
os.chdir(ROOT)
from datetime import date, timedelta
import pandas as pd
import pytest
import yaml
from trends import analysis, alerts, catalog, demo, discovery, emailer, report
from trends.collectors.google_trends import parse_frame
from trends.recommend import load_playbook, recommend, check_claims
from trends.store import Store

CFG = yaml.safe_load(open("config/config.yaml", encoding="utf-8"))
PB = load_playbook("config/playbook.yaml")
TODAY = date(2026, 12, 9)


@pytest.fixture(scope="module")
def an(tmp_path_factory):
    d = tmp_path_factory.mktemp("d")
    prods = catalog.build("config/catalog.csv", d / "catalog.json")["products"]
    cfg = dict(CFG, data_dir=str(d))
    uni = analysis.load_universe("config", str(d), cfg)
    s = Store(d)
    s.upsert(demo.generate(uni, TODAY))
    return analysis.analyze(s.rows(), uni, prods, cfg, PB, TODAY), uni, prods


def test_catalog_has_52_unique(an):
    assert len(an[2]) == 52 and len({p["handle"] for p in an[2]}) == 52


def test_analysis_scores_in_range_and_demo_flag(an):
    a = an[0]
    assert a["is_demo"] and a["n_with_data"] == a["n_keywords"]
    assert all(0 <= r["score"] <= 100 for r in a["records"] if r["status"] == "ok")
    assert {r["trend_type"] for r in a["records"]} >= {"emergente", "estable"}


def test_launch_products_are_mapped(an):
    pdrn = next(r for r in an[0]["records"] if r["keyword"] == "pdrn")
    assert "PDRN" in pdrn["products"][0]["title"] and pdrn["opportunity"] == "alta"


def test_no_data_is_not_invented(an):
    uni, prods = an[1], an[2]
    a = analysis.analyze([], uni, prods, CFG, PB, TODAY)
    assert a["n_with_data"] == 0 and all(r["score"] is None for r in a["records"])


def test_recommendations_respect_claim_guardrails(an):
    for entry in an[1]:
        for items in recommend(entry, an[2][:2], PB, "viral").values():
            assert not [x for x in items if check_claims(x, PB["banned_patterns"])]
    assert check_claims("un resultado milagroso", PB["banned_patterns"])


def test_unsegmented_sources_excluded_from_score(an):
    uni, prods = an[1], an[2]
    from trends.models import Obs
    rows = [{"date": (TODAY - timedelta(days=i * 7)).isoformat(), "source": "youtube", "keyword": "serum facial",
             "metric_type": "social_popularity", "geo": "UNSEGMENTED", "value": 100.0 + i, "unit": "", "note": ""}
            for i in range(20)]
    a = analysis.analyze(rows, uni, prods, CFG, PB, TODAY)
    r = next(x for x in a["records"] if x["keyword"] == "serum facial")
    assert r["status"] == "sin_datos" and r["series"][0]["used_in_score"] is False


def test_discovery_filters_and_promotes(tmp_path):
    d = discovery.Discovery(tmp_path)
    items = [("serum de bakuchiol", "autocomplete", 1), ("partido de river", "autocomplete", 2), ("niacinamida", "x", 1)]
    d.record(items, ["niacinamida"], "2026-12-01")
    d.record(items, ["niacinamida"], "2026-12-02")
    d.record(items, ["niacinamida"], "2026-12-03")
    prom = d.promoted(3, 2)
    assert [r["term"] for r in prom] == ["serum de bakuchiol"]


def test_trends_parse_uses_anchor_ratio():
    idx = pd.to_datetime(["2026-11-02", "2026-11-09", "2026-11-16"])
    df = pd.DataFrame({"niacinamida": [10, 20, 30], "crema facial": [100, 100, 50], "isPartial": [False, False, True]}, index=idx)
    obs = parse_frame(df, ["niacinamida"], "crema facial")
    assert [o.value for o in obs] == [10.0, 20.0]   # fila parcial descartada
    assert all(o.geo == "AR" and o.metric_type == "interest_index" for o in obs)


def test_alert_quota_and_cooldown(an, tmp_path):
    recs = [dict(r, score=90.0, opportunity="alta", trend_type="emergente", confidence="media", n_points=20,
                 growth={"mom": 300, "g90": 200, "yoy": None}) for r in an[0]["records"][:5]]
    path = tmp_path / "alerts.csv"
    sel = alerts.select_alerts(recs, CFG, path, TODAY)
    assert len(sel) == CFG["alerts"]["max_per_week"]
    alerts.record_alerts(sel, path, TODAY)
    assert alerts.select_alerts(recs, CFG, path, TODAY) == []          # cupo semanal agotado
    assert len(alerts.select_alerts(recs, CFG, path, TODAY + timedelta(days=8))) == 2   # otras keywords, nuevo cupo
    low = [dict(recs[0], confidence="baja")]
    assert alerts.select_alerts(low, CFG, tmp_path / "x.csv", TODAY) == []


def test_weekly_report_and_email_dry_run(an, tmp_path):
    rep = report.build(an[0], "weekly", CFG, {}, [], tmp_path, TODAY)
    assert rep["is_demo"] and len(rep["top"]) == 10 and rep["changes"]["first_report"]
    html = report.render_html(rep, CFG)
    assert "DATOS DE PRUEBA" in html and "Volumen/mes" in html
    st = emailer.send(CFG, "t", html, report.render_text(rep, CFG), dry_run=True, out_dir=tmp_path)
    assert st == "dry-run" and list(tmp_path.glob("mail-*.html"))
    report.save_snapshot(rep, tmp_path)
    rep2 = report.build(an[0], "weekly", CFG, {}, [], tmp_path, TODAY + timedelta(days=7))
    assert rep2["changes"]["first_report"] is False


def test_monthly_report_sections(an, tmp_path):
    rep = report.build(an[0], "monthly", CFG, {}, [], tmp_path, TODAY)
    assert {"consolidated", "emerging", "declining", "seasonal"} <= set(rep)
