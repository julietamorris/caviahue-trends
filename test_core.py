import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from datetime import date, timedelta
import pytest
from trends import metrics, scoring
from trends.models import Obs, GeoError
from trends.store import Store


def test_growth_formula():
    assert metrics.growth_pct(150, 100) == 50.0
    assert metrics.growth_pct(50, 100) == -50.0
    assert metrics.growth_pct(10, 0) is None
    assert metrics.growth_pct(None, 5) is None


def weekly(start, values):
    return [((start + timedelta(weeks=i)).isoformat(), v) for i, v in enumerate(values)]


def test_weekly_growth_mom_and_yoy():
    start = date(2025, 1, 6)
    vals = [10.0] * 60 + [20.0] * 4       # último mes duplica
    g = metrics.compute(weekly(start, vals), today=start + timedelta(weeks=63))
    assert g["mom"] == pytest.approx(100.0, abs=15)
    assert g["yoy"] is not None
    assert g["cadence"] == "semanal"


def test_no_data_when_previous_missing():
    pts = weekly(date(2026, 11, 2), [5, 6, 7, 8])
    g = metrics.compute(pts, today=date(2026, 11, 30))
    assert g["mom"] is None and g["yoy"] is None   # no inventa períodos


def test_monthly_series_keyword_planner():
    pts = [(f"2025-{m:02d}-01", 1000.0) for m in range(1, 13)] + [("2026-01-01", 1500.0)]
    g = metrics.compute(pts, today=date(2026, 1, 20))
    assert g["cadence"] == "mensual"
    assert g["mom"] == pytest.approx(50.0)
    assert g["yoy"] == pytest.approx(50.0)


def test_daily_points_resampled_weekly():
    pts = [((date(2026, 10, 5) + timedelta(days=i)).isoformat(), 10.0) for i in range(60)]
    p = metrics.prepare(pts)
    assert len(p) <= 10 and p[0][0].weekday() == 0


def test_store_upsert_dedupes(tmp_path):
    s = Store(tmp_path)
    o = Obs("2026-12-01", "google_trends", "Niacinamida", "interest_index", 40)
    assert s.upsert([o]) == (1, 0, 0)
    assert s.upsert([o]) == (0, 0, 1)
    o2 = Obs("2026-12-01", "google_trends", "niacinamida", "interest_index", 45)
    assert s.upsert([o2]) == (0, 1, 0)
    assert len(s.rows()) == 1


def test_geo_restriction():
    with pytest.raises(GeoError):
        Obs("2026-12-01", "x", "k", "interest_index", 1, geo="US")
    with pytest.raises(ValueError):
        Obs("2026-12-01", "x", "k", "volumen", 1)


T = dict(viral_spike_ratio=3.0, viral_max_persistence=0.4, decline_mom=-20, decline_g90=-20,
         consolidated_min_volume=5000, consolidated_min_index=40, consolidated_min_persistence=0.7,
         consolidated_max_abs_mom=30, emerging_g90=50, emerging_mom=40)


def test_classification():
    assert scoring.classify(None, None, None, None, None, None, T) == "sin_datos"
    assert scoring.classify(300, 100, 6.0, 0.25, 1000, None, T) == "viral"
    assert scoring.classify(-30, -40, 1, .5, 100, None, T) == "declive"
    assert scoring.classify(5, 10, 1.1, .9, 20000, None, T) == "consolidada"
    assert scoring.classify(60, 120, 1.5, .8, 800, None, T) == "emergente"
    assert scoring.classify(2, 3, 1, .5, 300, None, T) == "estable"


def test_score_range_and_saturation():
    w = dict(growth=25, volume=15, relevance=20, commercial=15, novelty=10, persistence=10, saturation=5)
    top = scoring.score(dict(growth=1, volume=1, relevance=1, commercial=1, novelty=1, persistence=1, saturation=0), w)
    low = scoring.score(dict(growth=0, volume=0, relevance=0, commercial=0, novelty=0, persistence=0, saturation=1), w)
    assert top == 100.0 and low == 0.0


def test_opportunity_level():
    assert scoring.opportunity_level(0.9, 2) == "alta"
    assert scoring.opportunity_level(0.9, 0) == "media"
    assert scoring.opportunity_level(0.2, 3) == "exploratoria"
