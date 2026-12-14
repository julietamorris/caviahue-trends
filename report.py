"""Informes semanal y mensual (datos + HTML/texto para el email) y exportación del dashboard."""
import json
from datetime import date
from html import escape
from pathlib import Path

from .recommend import CHANNELS, CHANNEL_LABEL

CAT = {"A": "Ingredientes y activos", "B": "Necesidades de piel", "C": "Productos", "D": "Tendencias",
       "E": "Marcas y competidores", "F": "Nuevas tendencias"}
TYPE_LABEL = {"viral": "Viral", "emergente": "Emergente", "consolidada": "Consolidada", "declive": "En declive",
              "estable": "Estable", "sin_datos": "Sin datos"}


def pct(x):
    return "n/d" if x is None else f"{x:+.0f}%"


def row(r):
    g = r.get("growth") or {}
    return {"keyword": r["keyword"], "category": CAT.get(r["category"], r["category"]), "score": r["score"],
            "type": TYPE_LABEL.get(r["trend_type"], r["trend_type"]), "opportunity": r["opportunity"],
            "mom": g.get("mom"), "g90": g.get("g90"), "yoy": g.get("yoy"),
            "volume": r.get("volume"), "index": r.get("index_latest"), "basis": r.get("basis", ""),
            "confidence": r.get("confidence", ""), "products": [p["title"] for p in r["products"]][:3]}


def _ok(an):
    return [r for r in an["records"] if r["status"] == "ok"]


def _snapshot_diff(cur_rows, prev_path):
    cur = {r["keyword"]: i + 1 for i, r in enumerate(cur_rows)}
    if not prev_path or not Path(prev_path).exists():
        return {"first_report": True, "new": [], "left": [], "movers": []}
    prev = json.loads(Path(prev_path).read_text(encoding="utf-8"))
    pr = {k["keyword"]: k for k in prev["top"]}
    new = [k for k in cur if k not in pr]
    left = [k for k in pr if k not in cur]
    movers = [{"keyword": k, "delta": round(r["score"] - pr[k]["score"], 1)} for k, r in
              ((x["keyword"], x) for x in cur_rows) if k in pr and abs(r["score"] - pr[k]["score"]) >= 8]
    return {"first_report": False, "new": new, "left": left, "movers": movers}


def build(analysis, kind, cfg, health, alerts_hist, reports_dir, today=None):
    today = today or date.today()
    ok = _ok(analysis)
    top = ok[:10 if kind == "weekly" else 15]
    growth = sorted([r for r in ok if (r["growth"]["mom"] is not None) and r["n_points"] >= 4],
                    key=lambda r: -r["growth"]["mom"])[:10]
    opps = [r for r in ok if r["opportunity"] == "alta" and r["trend_type"] != "declive"][:8]
    prev = sorted(Path(reports_dir).glob(f"{kind}-*.json"))
    diff = _snapshot_diff([x for x in top], prev[-1] if prev else None)
    rep = {"kind": kind, "date": today.isoformat(), "is_demo": analysis["is_demo"],
           "top": [row(r) for r in top], "growth": [row(r) for r in growth],
           "opportunities": [{**row(r), "recs": {ch: r["recs"][ch][:2] for ch in CHANNELS}} for r in opps],
           "changes": diff,
           "alerts": [a for a in alerts_hist if a["date"] > today.replace(day=1).isoformat()][-5:] if kind == "monthly"
           else alerts_hist[-3:],
           "stale_sources": {s: h for s, h in health.items() if h["stale"]},
           "coverage": f'{analysis["n_with_data"]} de {analysis["n_keywords"]} keywords con datos'}
    if kind == "monthly":
        rep["consolidated"] = [row(r) for r in ok if r["trend_type"] == "consolidada"][:10]
        rep["emerging"] = [row(r) for r in ok if r["trend_type"] == "emergente"][:10]
        rep["declining"] = [row(r) for r in ok if r["trend_type"] == "declive"][:10]
        rep["seasonal"] = [r["keyword"] for r in ok if str(r.get("seasonality", "")).startswith("recurrente")][:15]
    return rep


def save_snapshot(rep, reports_dir):
    Path(reports_dir).mkdir(parents=True, exist_ok=True)
    (Path(reports_dir) / f'{rep["kind"]}-{rep["date"]}.json').write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------- render ----------
def _table(rows, cols):
    th = "".join(f'<th style="text-align:left;padding:6px 8px;border-bottom:2px solid #1b4d5c;font-size:12px">{h}</th>' for h, _ in cols)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(f'<td style="padding:6px 8px;border-bottom:1px solid #e6e6e6;font-size:13px">{escape(str(f(r)))}</td>' for _, f in cols) + "</tr>"
    return f'<table style="border-collapse:collapse;width:100%">{th and "<tr>"+th+"</tr>"}{body}</table>'


COLS = [("Keyword", lambda r: r["keyword"]), ("Tipo", lambda r: r["type"]), ("Score", lambda r: r["score"]),
        ("Var. mensual", lambda r: pct(r["mom"])), ("90 días", lambda r: pct(r["g90"])),
        ("Volumen/mes", lambda r: "—" if r["volume"] is None else f'{r["volume"]:,.0f}'.replace(",", ".")),
        ("Índice rel.", lambda r: "—" if r["index"] is None else f'{r["index"]:.0f}'),
        ("Confianza", lambda r: r["confidence"])]


def render_html(rep, cfg):
    link = cfg.get("dashboard_url") or ""
    h = ['<div style="font-family:Arial,sans-serif;max-width:760px;margin:auto;color:#222">',
         f'<h2 style="color:#1b4d5c">Caviahue Trends · {"Informe semanal" if rep["kind"] == "weekly" else "Informe mensual"} · {rep["date"]}</h2>']
    if rep["is_demo"]:
        h.append('<p style="background:#fff3cd;padding:8px"><b>DATOS DE PRUEBA</b>: este informe usa datos ficticios.</p>')
    if link:
        h.append(f'<p><a href="{escape(link)}">Abrir el dashboard actualizado</a></p>')
    h.append(f'<p style="font-size:12px;color:#666">Mercado: Argentina · {rep["coverage"]}. "Volumen" son búsquedas mensuales '
             'estimadas (Keyword Planner); "Índice rel." es popularidad relativa, no cantidad de búsquedas.</p>')
    h.append("<h3>Tendencias más relevantes</h3>" + _table(rep["top"], COLS))
    h.append("<h3>Mayor crecimiento</h3>" + _table(rep["growth"], COLS))
    h.append("<h3>Oportunidades para la marca</h3>")
    for o in rep["opportunities"][:5]:
        h.append(f'<p><b>{escape(o["keyword"])}</b> · score {o["score"]} · {escape(o["type"])} · productos: {escape(", ".join(o["products"]) or "—")}</p><ul>')
        for ch in CHANNELS:
            if o["recs"][ch]:
                h.append(f'<li><b>{CHANNEL_LABEL[ch]}:</b> {escape(o["recs"][ch][0])}</li>')
        h.append("</ul>")
    c = rep["changes"]
    h.append("<h3>Cambios respecto al informe anterior</h3>")
    if c["first_report"]:
        h.append("<p>Es el primer informe: todavía no hay base de comparación.</p>")
    else:
        h.append(f'<p>Nuevas en el top: {escape(", ".join(c["new"]) or "ninguna")}. Salieron: {escape(", ".join(c["left"]) or "ninguna")}.</p>')
    if rep["kind"] == "monthly":
        for title, key in (("Tendencias consolidadas", "consolidated"), ("Emergentes", "emerging"), ("En declive", "declining")):
            h.append(f"<h3>{title}</h3>" + (_table(rep[key], COLS) if rep[key] else "<p>Ninguna este mes.</p>"))
        if rep["seasonal"]:
            h.append(f'<p>Keywords estacionales: {escape(", ".join(rep["seasonal"]))}</p>')
    if rep["stale_sources"]:
        h.append('<h3>Fuentes con problemas</h3><ul>' + "".join(
            f'<li>{escape(s)}: sin datos nuevos hace {v["days_since_ok"] if v["days_since_ok"] is not None else "—"} días</li>'
            for s, v in rep["stale_sources"].items()) + "</ul>")
    h.append('<p style="font-size:11px;color:#888">Las recomendaciones son sugerencias por reglas: validar claims con las fichas '
             'técnicas antes de publicar.</p></div>')
    return "".join(h)


def render_text(rep, cfg):
    t = [f'CAVIAHUE TRENDS · {rep["kind"].upper()} · {rep["date"]}']
    if rep["is_demo"]:
        t.append("*** DATOS DE PRUEBA ***")
    if cfg.get("dashboard_url"):
        t.append(f'Dashboard: {cfg["dashboard_url"]}')
    t.append(rep["coverage"])
    t.append("\nTOP TENDENCIAS")
    t += [f'{i+1}. {r["keyword"]} [{r["type"]}] score {r["score"]} · mensual {pct(r["mom"])} · 90d {pct(r["g90"])}'
          for i, r in enumerate(rep["top"])]
    t.append("\nMAYOR CRECIMIENTO")
    t += [f'- {r["keyword"]}: {pct(r["mom"])} (confianza {r["confidence"]})' for r in rep["growth"]]
    t.append("\nOPORTUNIDADES")
    for o in rep["opportunities"][:5]:
        t.append(f'* {o["keyword"]} (score {o["score"]}): ' + " | ".join(o["recs"][ch][0] for ch in CHANNELS if o["recs"][ch]))
    return "\n".join(t)


def render_alert(rec, cfg):
    g = rec["growth"]
    prods = ", ".join(p["title"] for p in rec["products"]) or "—"
    sub = f'Alerta: "{rec["keyword"]}" crece {pct(g["mom"])} ({TYPE_LABEL.get(rec["trend_type"])})'
    html = (f'<div style="font-family:Arial,sans-serif;max-width:640px"><h3 style="color:#1b4d5c">{escape(sub)}</h3>'
            f'<p>Score {rec["score"]} · crecimiento mensual {pct(g["mom"])} · 90 días {pct(g["g90"])} · confianza {rec["confidence"]}.</p>'
            f'<p>Base del dato: {escape(rec["basis"])}. Productos afines: {escape(prods)}.</p><ul>'
            + "".join(f'<li><b>{CHANNEL_LABEL[ch]}:</b> {escape(rec["recs"][ch][0])}</li>' for ch in CHANNELS if rec["recs"][ch])
            + "</ul>" + (f'<p><a href="{escape(cfg["dashboard_url"])}">Ver en el dashboard</a></p>' if cfg.get("dashboard_url") else "")
            + '<p style="font-size:11px;color:#888">Si es viral, confirmá que se sostenga antes de invertir.</p></div>')
    return sub, html, f'{sub}\nScore {rec["score"]}. Productos: {prods}.'
