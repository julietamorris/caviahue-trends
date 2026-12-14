"""Pinterest Trends API v5 (región AR, interés Belleza). Índice relativo y crecimiento.
Requiere app aprobada con acceso a Trends. El parseo es defensivo: el chequeo de conexiones
registra las claves reales de la respuesta para ajustar si Pinterest cambió el esquema."""
import base64
import os
import requests
from ..models import CollectResult, Obs, norm
from .base import Collector, CollectorError

API = "https://api.pinterest.com/v5"


class Pinterest(Collector):
    key = "pinterest"
    name = "pinterest"
    cadences = ("weekly",)
    env_required = ("PINTEREST_APP_ID", "PINTEREST_APP_SECRET", "PINTEREST_REFRESH_TOKEN")

    def _token(self):
        basic = base64.b64encode(f'{os.environ["PINTEREST_APP_ID"]}:{os.environ["PINTEREST_APP_SECRET"]}'.encode()).decode()
        r = requests.post(f"{API}/oauth/token", headers={"Authorization": f"Basic {basic}"},
                          data={"grant_type": "refresh_token", "refresh_token": os.environ["PINTEREST_REFRESH_TOKEN"]}, timeout=30)
        if r.status_code != 200:
            raise CollectorError(f"Pinterest OAuth {r.status_code}: {r.text[:150]}")
        return r.json()["access_token"]

    def run(self, today):
        tok = self._token()
        region, interests = self.opts.get("region", "AR"), self.opts.get("interests", "beauty")
        known = {norm(k["t"]) for k in self.universe}
        res = CollectResult()
        for trend_type in ("growing", "monthly"):
            r = requests.get(f"{API}/trends/keywords/{region}/top/{trend_type}", headers={"Authorization": f"Bearer {tok}"},
                             params={"interests": interests, "limit": 50}, timeout=30)
            if r.status_code != 200:
                res.notes.append(f"{trend_type}: HTTP {r.status_code} {r.text[:120]}")
                res.partial = True
                continue
            items = r.json().get("trends", [])
            if items:
                res.notes.append(f"{trend_type}: claves de ejemplo {sorted(items[0].keys())}")
            for it in items:
                kw = (it.get("keyword") or "").strip().lower()
                if not kw:
                    continue
                ts = it.get("time_series") or {}
                if norm(kw) in known and ts:
                    for d, v in ts.items():
                        try:
                            res.obs.append(Obs(str(d)[:10], self.name, kw, "social_popularity", float(v), "AR",
                                               "índice relativo Pinterest", f"{trend_type}"))
                        except Exception:
                            continue
                res.discovered.append((kw, self.name, it.get("pct_growth_mom", it.get("pct_growth_wow", ""))))
        return res
