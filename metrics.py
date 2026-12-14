"""Cálculo de crecimiento con períodos comparables.
Fórmula: Crecimiento (%) = (actual - anterior) / anterior * 100."""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median, correlation


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(x)


def growth_pct(cur, prev):
    if cur is None or prev is None or prev == 0:
        return None
    return (cur - prev) / prev * 100.0


def prepare(points):
    """points: [(fecha, valor)] -> serie ordenada. Si es diaria/semanal se
    resume a promedios semanales (lunes) para que los períodos sean comparables."""
    pts = sorted((_d(d), float(v)) for d, v in points)
    if len(pts) >= 3:
        gaps = [(pts[i + 1][0] - pts[i][0]).days for i in range(len(pts) - 1)]
        if median(gaps) <= 10:
            b = defaultdict(list)
            for d, v in pts:
                b[d - timedelta(days=d.weekday())].append(v)
            pts = sorted((m, mean(vs)) for m, vs in b.items())
    return pts


def cadence_days(pts):
    if len(pts) < 2:
        return None
    return median([(pts[i + 1][0] - pts[i][0]).days for i in range(len(pts) - 1)])


def _window(pts, end, days):
    return [v for d, v in pts if end - timedelta(days=days) < d <= end]


def _period(pts, as_of, offset, days=28):
    """Compara la ventana de 4 semanas (as_of-28, as_of] con la misma ventana desplazada 'offset' días
    (28 = mes anterior, 84 = 90 días, 364 = año anterior; múltiplos de 7 para alinear semanas)."""
    cur = _window(pts, as_of, days)
    prev = _window(pts, as_of - timedelta(days=offset), days)
    if not cur or not prev:
        return None
    if max(len(cur), len(prev)) > 2 * min(len(cur), len(prev)):
        return None  # cadencias distintas: no comparable
    c, p = mean(cur), mean(prev)
    return {"current": c, "previous": p, "pct": growth_pct(c, p), "n_cur": len(cur), "n_prev": len(prev)}


def _nearest(pts, target, tol=6):
    best = min(pts, key=lambda p: abs((p[0] - target).days))
    return best if abs((best[0] - target).days) <= tol else None


def _monthly(pts):
    """Series mensuales (Keyword Planner): compara el último mes con 1, 3 y 12 meses antes."""
    last_d, last_v = pts[-1]
    res = {}
    for name, months in (("mom", 1), ("g90", 3), ("yoy", 12)):
        y, m = last_d.year, last_d.month - months
        while m <= 0:
            m += 12
            y -= 1
        prev = _nearest(pts, date(y, m, 1))
        res[name] = None if prev is None else {
            "current": last_v, "previous": prev[1], "pct": growth_pct(last_v, prev[1]), "n_cur": 1, "n_prev": 1}
    return res


def evolution_12m(pts, as_of):
    b = defaultdict(list)
    for d, v in pts:
        if d > as_of - timedelta(days=366):
            b[d.strftime("%Y-%m")].append(v)
    return [{"month": k, "value": round(mean(v), 2)} for k, v in sorted(b.items())]


def spike_and_persistence(pts):
    """spike_ratio: máximo de las últimas 8 semanas / mediana previa.
    persistence: fracción de las últimas 8 semanas por encima de la mediana previa."""
    vals = [v for _, v in pts]
    if len(vals) < 16:
        return None, None
    last8, base = vals[-8:], vals[:-8]
    med = median(base)
    if med <= 0:
        return None, None
    return max(last8) / med, sum(1 for v in last8 if v >= med) / 8.0


def seasonality(pts):
    """'recurrente' si el último año correlaciona con el anterior (r>=0.6)."""
    vals = [v for _, v in pts]
    if len(vals) < 104:
        return "n/d (menos de 24 meses de histórico)"
    a, b = vals[-52:], vals[-104:-52]
    try:
        r = correlation(a, b)
    except Exception:
        return "n/d"
    return "recurrente (estacional)" if r >= 0.6 else "emergente / no estacional"


def compute(points, today=None):
    """Devuelve las métricas de crecimiento de una serie, o None si no hay datos."""
    if not points:
        return None
    today = _d(today) if today else date.today()
    pts = prepare(points)
    cad = cadence_days(pts)
    monthly = cad is not None and cad >= 25
    as_of = pts[-1][0]
    if monthly:
        g = _monthly(pts)
        latest = pts[-1][1]
    else:
        g = {"mom": _period(pts, as_of, 28), "g90": _period(pts, as_of, 84), "yoy": _period(pts, as_of, 364)}
        latest = mean(_window(pts, as_of, 28)) if _window(pts, as_of, 28) else pts[-1][1]
    spike, pers = (None, None) if monthly else spike_and_persistence(pts)
    return {
        "latest": latest, "last_date": as_of.isoformat(), "n_points": len(pts),
        "stale_days": (today - as_of).days, "cadence": "mensual" if monthly else "semanal",
        "mom": g["mom"]["pct"] if g.get("mom") else None,
        "g90": g["g90"]["pct"] if g.get("g90") else None,
        "yoy": g["yoy"]["pct"] if g.get("yoy") else None,
        "spike_ratio": spike, "persistence": pers,
        "seasonality": "n/d (serie mensual)" if monthly else seasonality(pts),
        "evolution_12m": evolution_12m(pts, as_of),
    }
