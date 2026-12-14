import csv
from datetime import date
from trends.collectors.brand_listening import FIELDS, sentiment, summarize


def test_sentiment():
    assert sentiment("Me encanta, excelente crema") == "positivo"
    assert sentiment("Denuncia y queja por alergia") == "negativo"
    assert sentiment("Nueva línea de cremas") == "neutral"


def test_summarize(tmp_path):
    rows = [("a", "2026-12-10", "own", "Cremas Caviahue", "Infobae", "Excelente lanzamiento", "positivo"),
            ("b", "2026-12-11", "competitor", "vichy skincare", "Clarín", "Vichy nueva crema", "neutral")]
    with open(tmp_path / "mentions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(FIELDS); w.writerows(rows)
    s = summarize(tmp_path, date(2026, 12, 14))
    assert s["n_30d"] == 1 and s["share_of_voice_30d"] == {"Caviahue": 1, "vichy": 1}
    assert summarize(tmp_path / "x")["available"] is False
