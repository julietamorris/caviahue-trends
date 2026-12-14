"""Score de oportunidad 0-100 y clasificación de tendencias."""
import math


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def growth_component(mom, g90):
    m = _clamp((mom or 0) / 100.0) if mom is not None else 0.0
    g = _clamp((g90 or 0) / 200.0) if g90 is not None else 0.0
    if mom is None and g90 is None:
        return 0.0
    if g90 is None:
        return m
    if mom is None:
        return g
    return 0.6 * m + 0.4 * g


def volume_component(volume, index_latest):
    """Volumen real (escala log; 100k búsquedas/mes ≈ 1.0). Si solo hay índice relativo,
    se usa con descuento (0.6) porque no es cantidad de búsquedas."""
    v = _clamp(math.log10(volume + 1) / 5.0) if volume else 0.0
    i = _clamp((index_latest or 0) / 100.0) * 0.6 if index_latest else 0.0
    return max(v, i)


def novelty_component(first_seen_days, discovered):
    if discovered:
        return 1.0 if (first_seen_days is None or first_seen_days <= 60) else 0.5
    if first_seen_days is None:
        return 0.2
    return _clamp(1.0 - first_seen_days / 365.0, 0.1, 0.6)


def commercial_component(n_products, intent):
    base = {"t": 1.0, "i": 0.6}.get(intent, 0.6)
    cover = _clamp(n_products / 3.0)
    return base * cover


def score(comp, weights):
    """comp: dict con valores 0-1; 'saturation' se invierte (más saturación, menos puntos)."""
    total = 0.0
    for k, w in weights.items():
        v = comp.get(k, 0.0)
        if k == "saturation":
            v = 1.0 - v
        total += w * v
    return round(100.0 * total / sum(weights.values()), 1)


def classify(mom, g90, spike, persistence, volume, index_latest, thresholds):
    """Tipo de tendencia: viral, emergente, consolidada, declive, estable o sin_datos."""
    t = thresholds
    if mom is None and g90 is None:
        return "sin_datos"
    if spike is not None and persistence is not None and spike >= t["viral_spike_ratio"] \
            and persistence < t["viral_max_persistence"]:
        return "viral"
    if mom is not None and g90 is not None and mom <= t["decline_mom"] and g90 <= t["decline_g90"]:
        return "declive"
    big = (volume or 0) >= t["consolidated_min_volume"] or (index_latest or 0) >= t["consolidated_min_index"]
    if big and persistence is not None and persistence >= t["consolidated_min_persistence"] \
            and abs(mom or 0) <= t["consolidated_max_abs_mom"]:
        return "consolidada"
    if (g90 is not None and g90 >= t["emerging_g90"]) or (mom is not None and mom >= t["emerging_mom"]):
        return "emergente"
    return "estable"


def opportunity_level(relevance, n_products):
    if relevance >= 0.7 and n_products >= 1:
        return "alta"
    if relevance >= 0.4:
        return "media"
    return "exploratoria"
