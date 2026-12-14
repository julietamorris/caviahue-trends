"""Línea de comandos. Uso: python -m trends.cli <comando> (ver --help)."""
import argparse, json, os, sys, time, traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from . import alerts as alerts_mod, analysis, catalog, demo as demo_mod, emailer, report, site as site_mod
from .collectors.brand_listening import summarize as listening_summary
from .collectors import ALL
from .discovery import Discovery
from .recommend import load_playbook
from .runlog import RunLog
from .store import Store


def load_cfg():
    cfg = yaml.safe_load(open(os.environ.get("TRENDS_CONFIG", "config/config.yaml"), encoding="utf-8"))
    if os.environ.get("TRENDS_DATA_DIR"):
        cfg["data_dir"] = os.environ["TRENDS_DATA_DIR"]
    return cfg


def today_ar():
    return datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date()


def modes_for(d):
    m = ["daily"]
    if d.weekday() == 3:
        m.append("midweek")
    if d.weekday() == 0:
        m.append("weekly")
        if d.day <= 7:
            m.append("monthly")
    return m


def context(cfg):
    prods = catalog.load(f'{cfg["data_dir"]}/catalog.json') if Path(f'{cfg["data_dir"]}/catalog.json').exists() \
        else catalog.load("data/catalog.json")
    universe = analysis.load_universe("config", cfg["data_dir"], cfg)
    return prods, universe


def run_analysis(cfg, today=None):
    prods, universe = context(cfg)
    rows = Store(cfg["data_dir"]).rows()
    return analysis.analyze(rows, universe, prods, cfg, load_playbook("config/playbook.yaml"), today or today_ar())


# ---------------- comandos ----------------
def cmd_collect(a, cfg):
    d = today_ar()
    modes = a.modes.split(",") if a.modes else modes_for(d)
    prods, universe = context(cfg)
    store, log, disc = Store(cfg["data_dir"]), RunLog(cfg["data_dir"]), Discovery(cfg["data_dir"])
    print(f"Fecha {d} · modos: {modes}")
    for cls in ALL:
        c = cls(cfg, universe)
        if a.only and c.key != a.only:
            continue
        if not c.enabled() or not (set(c.cadences) & set(modes)):
            continue
        miss = c.missing_env()
        if miss:
            log.add("collect", c.key, "skipped", message=f"faltan variables: {', '.join(miss)}")
            print(f"- {c.key}: omitida (faltan {', '.join(miss)})")
            continue
        t0 = time.time()
        try:
            res = c.run(d)
            new, upd, same = store.upsert(res.obs)
            added = disc.record(res.discovered, [k["t"] for k in universe], d.isoformat())
            status = "partial" if res.partial else "ok"
            msg = f"nuevas={new} actualizadas={upd} iguales={same} descubiertas={added}; " + " | ".join(res.notes)[:200]
            log.add("collect", c.key, status, len(res.obs), time.time() - t0, msg)
            print(f"- {c.key}: {status} ({len(res.obs)} obs)")
        except Exception as e:
            log.add("collect", c.key, "error", 0, time.time() - t0, f"{type(e).__name__}: {e}")
            print(f"- {c.key}: ERROR {type(e).__name__}: {str(e)[:120]}")
            traceback.print_exc(limit=1)
    return 0


def cmd_analyze(a, cfg):
    an = run_analysis(cfg)
    log = RunLog(cfg["data_dir"])
    health = log.health(cfg["alerts"]["source_stale_days"])
    out = {"analysis": an, "health": health, "brand": cfg["brand"], "listening": listening_summary(cfg["data_dir"], today_ar()),
           "alerts": alerts_mod.history(f'{cfg["data_dir"]}/alerts.csv')[-20:],
           "limitations": ["Google Trends e índices de Pinterest/TikTok son popularidad relativa, no cantidad de búsquedas.",
                           "Solo Keyword Planner informa volumen mensual de búsquedas en Argentina.",
                           "Fuentes marcadas UNSEGMENTED no segmentan por Argentina y no entran al score."]}
    Path(cfg["site_dir"]).mkdir(parents=True, exist_ok=True)
    Path(cfg["site_dir"], "data.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f'data.json: {an["n_with_data"]}/{an["n_keywords"]} keywords con datos')
    return 0


def cmd_report(a, cfg):
    an = run_analysis(cfg)
    log = RunLog(cfg["data_dir"])
    health = log.health(cfg["alerts"]["source_stale_days"])
    cmd_analyze(a, cfg)
    dash = site_mod.build(cfg["site_dir"])
    rep = report.build(an, a.kind, cfg, health, alerts_mod.history(f'{cfg["data_dir"]}/alerts.csv'),
                       f'{cfg["data_dir"]}/reports', today_ar())
    if not rep["top"]:
        print("Sin datos suficientes para informar: no se envía el informe.")
        log.add("report", a.kind, "skipped", message="sin datos")
        return 0
    label = "Informe semanal" if a.kind == "weekly" else "Informe mensual"
    status = emailer.send(cfg, f'{label} · {rep["date"]}', report.render_html(rep, cfg), report.render_text(rep, cfg),
                          a.dry_run, tag=a.kind, attachment=dash)
    if not (a.dry_run or an["is_demo"]):
        report.save_snapshot(rep, f'{cfg["data_dir"]}/reports')
    log.add("report", a.kind, "ok" if status == "enviado" else status)
    print(f"{label}: {status}")
    return 0


def cmd_alerts(a, cfg):
    an = run_analysis(cfg)
    path = f'{cfg["data_dir"]}/alerts.csv'
    sel = alerts_mod.select_alerts(an["records"], cfg, path, today_ar())
    for r in sel:
        sub, html, text = report.render_alert(r, cfg)
        if an["is_demo"]:
            sub = "[DATOS DE PRUEBA] " + sub
        print(emailer.send(cfg, sub, html, text, a.dry_run, tag="alerta"), "-", sub)
    if sel and not a.dry_run:
        alerts_mod.record_alerts(sel, path, today_ar())
    log = RunLog(cfg["data_dir"])
    stale = {s: h for s, h in log.health(cfg["alerts"]["source_stale_days"]).items()
             if h["stale"] and h["last_status"] != "skipped"}
    marker = Path(cfg["data_dir"]) / ".last_health_alert"
    due = not marker.exists() or (today_ar() - date.fromisoformat(marker.read_text().strip())).days >= 7
    if stale and due:
        txt = "Fuentes sin datos nuevos:\n" + "\n".join(f'- {s}: {h["last_status"]} · {h["last_message"][:120]}' for s, h in stale.items())
        emailer.send(cfg, "Fuentes con problemas", f"<pre>{txt}</pre>", txt, a.dry_run, tag="salud")
        if not a.dry_run:
            marker.write_text(today_ar().isoformat())
    print(f"Alertas: {len(sel)} · fuentes con problemas: {len(stale)}")
    return 0


def cmd_check(a, cfg):
    _, universe = context(cfg)
    lines = ["# Chequeo de conexiones", f"Fecha: {datetime.now(timezone.utc).isoformat(timespec='seconds')}", "",
             "| Fuente | Estado | Detalle |", "|---|---|---|"]
    for cls in ALL:
        c = cls(cfg, universe, limit=2)
        miss = c.missing_env()
        if miss:
            lines.append(f"| {c.key} | FALTAN CREDENCIALES | {', '.join(miss)} |")
            continue
        try:
            res = c.run(today_ar())
            lines.append(f'| {c.key} | {"PARCIAL" if res.partial else "OK"} | obs={len(res.obs)} descubiertas={len(res.discovered)} · {" / ".join(res.notes)[:300]} |')
        except Exception as e:
            lines.append(f"| {c.key} | ERROR | {type(e).__name__}: {str(e)[:250]} |")
    Path("out").mkdir(exist_ok=True)
    Path("out/check-report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


def cmd_demo(a, cfg):
    cfg["data_dir"], cfg["site_dir"] = "data_demo", "site_demo"
    Path("data_demo").mkdir(exist_ok=True)
    catalog.build("config/catalog.csv", "data_demo/catalog.json")
    prods, universe = context(cfg)
    Store("data_demo").upsert(demo_mod.generate(universe, today_ar()))
    return cmd_analyze(a, cfg)


def cmd_build_catalog(a, cfg):
    out = catalog.build(a.csv, f'{cfg["data_dir"]}/catalog.json')
    print(f'{out["n"]} productos')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="trends")
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("collect"); c.add_argument("--modes"); c.add_argument("--only"); c.set_defaults(f=cmd_collect)
    sp.add_parser("analyze").set_defaults(f=cmd_analyze)
    r = sp.add_parser("report"); r.add_argument("--kind", choices=["weekly", "monthly"], required=True)
    r.add_argument("--dry-run", action="store_true"); r.set_defaults(f=cmd_report)
    al = sp.add_parser("alerts"); al.add_argument("--dry-run", action="store_true"); al.set_defaults(f=cmd_alerts)
    sp.add_parser("build-site").set_defaults(f=lambda a, cfg: print(site_mod.build(cfg["site_dir"])) or 0)
    sp.add_parser("check").set_defaults(f=cmd_check)
    sp.add_parser("demo").set_defaults(f=cmd_demo)
    b = sp.add_parser("build-catalog"); b.add_argument("--csv", default="config/catalog.csv"); b.set_defaults(f=cmd_build_catalog)
    m = sp.add_parser("modes"); m.set_defaults(f=lambda a, cfg: print(",".join(modes_for(today_ar()))) or 0)
    a = p.parse_args(argv)
    return a.f(a, load_cfg())


if __name__ == "__main__":
    sys.exit(main())
