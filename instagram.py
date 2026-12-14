"""Instagram Graph API · Business Discovery: seguidores y engagement de cuentas de competidores
(y la propia). Solo funciona con cuentas Business/Creator. No mide hashtags ni búsquedas."""
import os
import requests
import yaml
from ..models import CollectResult, Obs
from .base import Collector, CollectorError

GRAPH = "https://graph.facebook.com/v21.0"


class Instagram(Collector):
    key = "instagram"
    name = "instagram"
    cadences = ("weekly",)
    env_required = ("META_ACCESS_TOKEN", "IG_USER_ID")

    def accounts(self):
        comp = yaml.safe_load(open("config/competitors.yaml", encoding="utf-8"))
        acc = [(f"brand:{b['name']}", b["instagram"]) for b in comp["brands"] if b.get("instagram")]
        if comp.get("own_instagram"):
            acc.append(("brand:caviahue", comp["own_instagram"]))
        return acc

    def run(self, today):
        res = CollectResult()
        accounts = self.accounts()
        if not accounts:
            res.partial = True
            res.notes.append("Sin cuentas en config/competitors.yaml: completá los usuarios de Instagram.")
            return res
        for kw, handle in accounts[: self.limit] if self.limit else accounts:
            fields = (f"business_discovery.username({handle})"
                      "{followers_count,media_count,media.limit(12){like_count,comments_count}}")
            r = requests.get(f'{GRAPH}/{os.environ["IG_USER_ID"]}', params={"fields": fields,
                             "access_token": os.environ["META_ACCESS_TOKEN"]}, timeout=30)
            if r.status_code != 200:
                res.notes.append(f"{handle}: HTTP {r.status_code} {r.text[:120]}")
                res.partial = True
                continue
            bd = r.json()["business_discovery"]
            f = bd.get("followers_count")
            if f:
                res.obs.append(Obs(today.isoformat(), self.name, kw, "social_popularity", f, "AR",
                                   "seguidores", f"cuenta @{handle} (se asume cuenta de Argentina)"))
                media = bd.get("media", {}).get("data", [])
                if media:
                    eng = sum(m.get("like_count", 0) + m.get("comments_count", 0) for m in media) / len(media) / f * 100
                    res.obs.append(Obs(today.isoformat(), self.name, kw, "engagement", round(eng, 3), "AR",
                                       "% de seguidores por post (últimos 12)", f"@{handle}"))
        return res
