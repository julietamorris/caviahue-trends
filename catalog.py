"""Lee el CSV de catálogo (export de Shopify) y arma data/catalog.json con
tipo de producto, activos y necesidades detectadas, para mapear keyword -> producto."""
import csv, json, re
from pathlib import Path
from .models import norm

ACTIVES = {
    "agua termal": ["agua termal", "thermal water"],
    "acido hialuronico": ["hialuron", "hyaluron"],
    "retinal": ["retinal", "retinaldehyde"],
    "retinol": ["retinol"],
    "vitamina c": ["vitamina c", "ascorb"],
    "niacinamida": ["niacinamid"],
    "peptidos": ["peptid"],
    "vitamina e": ["vitamina e", "tocoferol", "tocopher"],
    "provitamina b5": ["b5", "pantenol", "panthenol"],
    "aloe": ["aloe"],
    "manzanilla": ["manzanilla", "chamomil", "bisabolol"],
    "urea": ["urea"],
    "cbd": ["cbd", "cannabidiol"],
    "centella": ["centella", "madecass", "asiatic", "cica$"],
    "vitamina k": ["vitamina k", "k3", "phytonadione"],
    "cafeina": ["cafein", "caffein"],
    "palta": ["palta", "persea", "avocado"],
    "zinc": ["zinc"],
    "fango": ["fango"],
    "coenzima q10": ["q10", "coenzima"],
    "escualano": ["escualano", "squalane"],
    "alantoina": ["alantoin"],
    "pdrn": ["pdrn"],
}
NEEDS = {
    "arrugas": ["arruga", "lineas de expresion", "antiage", "anti-age", "antiedad", "antiage"],
    "manchas": ["mancha", "pigment", "melasma", "tono uniforme"],
    "hidratacion": ["hidrata", "deshidrat", "sequedad", "piel seca"],
    "piel sensible": ["sensible", "reactiv", "irritad", "calma"],
    "acne": ["acne", "imperfecc", "grasa", "sebo", "poros"],
    "luminosidad": ["lumin", "glow", "brillo", "opaca"],
    "firmeza": ["firmeza", "flaccid", "lifting", "elastic"],
    "barrera cutanea": ["barrera"],
    "ojeras": ["ojera", "bolsas", "contorno"],
    "proteccion solar": ["fps", "spf", "solar", "protector"],
    "limpieza": ["limpia", "desmaquill"],
    "piel madura": ["madura", "menopaus", "50+"],
}


def _has(text, keys):
    """Coincidencia por inicio de palabra ('uv' no matchea 'nuevo'); 'x$' exige palabra completa."""
    for k in keys:
        pat = (r"\b" + re.escape(k[:-1]) + r"\b") if k.endswith("$") else (r"\b" + re.escape(k))
        if re.search(pat, text):
            return True
    return False


def kind_of(title: str, handle: str) -> str:
    t = norm(title)
    if any(w in t for w in ("rutina", "kit", "combo", "pack", "trio")):
        return "kit"
    rules = [("protector solar", ("protector", "fps", "solar", "fotoprot")),
             ("serum", ("serum",)), ("contorno de ojos", ("contorno",)),
             ("limpieza", ("gel de limpieza", "espuma", "leche", "micelar", "limpiador", "desmaquill")),
             ("agua termal", ("agua termal",)), ("bruma", ("bruma",)), ("tonico", ("tonico",)),
             ("fango", ("fango",)), ("mascara", ("mascara",)),
             ("manos", ("manos",)), ("cuerpo", ("corporal", "cuerpo", "emoliente", "emulsion", "estrias")),
             ("crema facial", ("crema", "hidratante", "gel crema", "emulsion facial"))]
    for name, words in rules:
        if any(w in t for w in words):
            return name
    return "otro"


def build(csv_path, out_path):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    ing_col = next((c for c in rows[0] if c.lower().startswith("ingredientes")), None)
    ben_col = next((c for c in rows[0] if c.lower().startswith("beneficios")), None)
    seen, products = set(), []
    for r in rows:
        h = r["Handle"].strip()
        if not h or h in seen:
            continue
        seen.add(h)
        title = r.get("Title", "").strip()
        clean = lambda x: re.sub(r"<[^>]+>", " ", norm(x or ""))
        ing = (r.get(ing_col, "") if ing_col else "").strip()
        # activos: título + ingredientes + beneficios; el cuerpo solo si el producto no tiene ingredientes cargados
        # (el cuerpo suele mencionar otros productos de la rutina y genera falsos positivos)
        text_act = clean(" ".join([title, ing, r.get(ben_col, "") if ben_col else "", r.get("Tags", ""),
                                   "" if ing else r.get("Body (HTML)", "")]))
        # las necesidades se leen solo de título, beneficios y tags (el cuerpo menciona demasiadas cosas)
        text_need = clean(" ".join([title, r.get(ben_col, "") if ben_col else "", r.get("Tags", "")]))
        actives = [a for a, keys in ACTIVES.items() if _has(text_act, keys)]
        needs = [n for n, keys in NEEDS.items() if _has(text_need, keys)]
        products.append({"handle": h, "title": title, "kind": kind_of(title, h),
                         "actives": actives, "needs": needs, "price": r.get("Variant Price", "")})
    out = {"products": products, "n": len(products)}
    Path(out_path).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))["products"]


def match_products(entry, products, limit=4):
    """Productos del catálogo que responden a una keyword (por activos, tipo, necesidades o handle)."""
    scores = []
    for p in products:
        s = 0
        if p["handle"] in entry.get("h", []):
            s += 10
        s += 3 * len(set(entry.get("a", [])) & set(p["actives"]))
        s += 3 * (p["kind"] in entry.get("k", []))
        s += 2 * len(set(entry.get("n", [])) & set(p["needs"]))
        if p["kind"] == "kit" and "kit" not in entry.get("k", []):
            s -= 2
        if s >= 3:
            scores.append((s, p))
    scores.sort(key=lambda x: -x[0])
    return [p for _, p in scores[:limit]]
