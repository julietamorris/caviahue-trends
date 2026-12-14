"""Motor de recomendaciones por reglas (100% gratuito). Combina la biblioteca de
ángulos (config/playbook.yaml) con los productos del catálogo que responden a cada keyword."""
import re
import yaml

CAT_TYPE = {"A": "ingrediente", "B": "necesidad", "C": "producto", "D": "tendencia", "E": "marca", "F": "nueva"}
CHANNELS = ("seo", "organico", "ads", "email", "comercial")
CHANNEL_LABEL = {"seo": "SEO y ecommerce", "organico": "Contenido orgánico", "ads": "Publicidad",
                 "email": "Email marketing", "comercial": "Oportunidad comercial"}


def load_playbook(path):
    return yaml.safe_load(open(path, encoding="utf-8"))


def check_claims(text, banned):
    """Devuelve los patrones prohibidos que aparecen en el texto (debe ser lista vacía)."""
    low = text.lower()
    return [b for b in banned if re.search(re.escape(b.lower()), low)]


def recommend(entry, products, playbook, trend_type="estable"):
    typ = CAT_TYPE.get(entry["c"], "tendencia")
    block = playbook["types"][typ]
    p1 = products[0]["title"].title() if products else "el producto más afín del catálogo"
    p2 = products[1]["title"].title() if len(products) > 1 else p1
    activo = (entry.get("a") or [entry["t"]])[0]
    ctx = {"kw": entry["t"], "prod": p1, "prod2": p2, "activo": activo, "origen": playbook["origen"]}
    out = {ch: [s.format(**ctx) for s in block.get(ch, [])] for ch in CHANNELS}
    if trend_type == "viral":
        out["organico"].insert(0, f"Tendencia VIRAL: reaccionar rápido con contenido liviano sobre '{entry['t']}'; "
                                  "no invertir en campañas pagas hasta confirmar que se sostiene.")
    if trend_type == "declive":
        out["ads"] = [f"No incrementar inversión en '{entry['t']}'; reasignar presupuesto a keywords en crecimiento."]
    if "agua termal" in entry.get("a", []) or entry["t"].startswith("agua termal"):
        out["organico"].append("Reforzar la prueba de origen (lugar, volcán, imágenes reales): es el diferencial frente "
                               "a marcas que dicen 'termal' sin mostrarlo.")
    for ch, items in out.items():
        for s in items:
            bad = check_claims(s, playbook["banned_patterns"])
            assert not bad, f"Claim prohibido {bad} en: {s}"
    return out
