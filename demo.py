"""Datos FICTICIOS para probar el sistema de punta a punta. Se guardan siempre en una carpeta
aparte (data_demo/) y con fuentes 'demo:*' para que nunca se mezclen con datos reales."""
import random
from datetime import date, timedelta
from .models import Obs

PROFILES = ("estable", "emergente", "viral", "declive", "consolidada")


def generate(universe, today, seed=42):
    rng = random.Random(seed)
    obs = []
    monday = today - timedelta(days=today.weekday())
    for n, k in enumerate(universe):
        prof = PROFILES[(n * 7 + len(k["t"])) % len(PROFILES)]
        base = rng.uniform(8, 40) * (0.5 + k["r"])
        vol0 = int(rng.uniform(300, 30000) * (0.4 + k["r"]))
        weeks = 110
        for w in range(weeks):
            d = monday - timedelta(weeks=weeks - 1 - w)
            t = w / (weeks - 1)
            v = base * (1 + 0.15 * rng.uniform(-1, 1))
            if prof == "emergente":
                v *= 1 + 2.2 * max(0, t - 0.7) / 0.3
            elif prof == "viral" and w >= weeks - 2:
                v *= 7 if w == weeks - 1 else 4
            elif prof == "declive":
                v *= 1 - 0.65 * min(1, max(0, t - 0.8) / 0.12)
            elif prof == "consolidada":
                v *= 1 + 0.5 * t
            obs.append(Obs(d.isoformat(), "demo:google_trends", k["t"], "interest_index", round(max(v, 0.5), 2), "AR",
                           "DEMO", "dato ficticio"))
        for m in range(12, -1, -1):
            y, mo = today.year, today.month - m
            while mo <= 0:
                mo += 12
                y -= 1
            f = 1 + (0.4 if prof == "emergente" and m < 3 else 0) - (0.3 if prof == "declive" and m < 3 else 0)
            obs.append(Obs(date(y, mo, 1).isoformat(), "demo:keyword_planner", k["t"], "search_volume",
                           int(vol0 * f * (1 + rng.uniform(-0.1, 0.1))), "AR", "DEMO", "dato ficticio"))
        obs.append(Obs(date(today.year, today.month, 1).isoformat(), "demo:keyword_planner", k["t"], "competition_index",
                       rng.randint(10, 90), "AR", "DEMO", "dato ficticio"))
    return obs
