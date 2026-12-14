"""TikTok Creative Center vía un scraper de Apify (no existe API oficial de tendencias).
La vista pública devuelve una muestra acotada de hashtags por filtro: sirve para DESCUBRIR
tendencias de Argentina, no para medir una keyword específica. Mide popularidad, no búsquedas."""
import os
import requests
from ..discovery import is_relevant
from ..models import CollectResult, Obs, norm
from .base import Collector, CollectorError


def _g(item, *names):
    for n in names:
        if item.get(n) not in (None, ""):
            return item[n]
    return None


class TikTok(Collector):
    key = "tiktok"
    name = "tiktok"
    cadences = ("weekly", "midweek")
    env_required = ("APIFY_TOKEN",)

    def run(self, today):
        actor = self.opts.get("actor", "webdata_labs~tiktok-hashtag-trends-scraper")
        body = {"countries": [self.opts.get("country", "AR")], "periods": [str(self.opts.get("period", "30"))],
                "scanAllIndustries": True, "maxResults": self.limit or self.opts.get("max_results", 150)}
        r = requests.post(f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items",
                          params={"token": os.environ["APIFY_TOKEN"]}, json=body, timeout=300)
        if r.status_code not in (200, 201):
            raise CollectorError(f"Apify {r.status_code}: {r.text[:200]}")
        items = r.json()
        res = CollectResult()
        if not items:
            res.partial = True
            res.notes.append("Apify no devolvió filas para Argentina.")
            return res
        res.notes.append(f"claves de ejemplo: {sorted(items[0].keys())[:15]}")
        known = {norm(k["t"]) for k in self.universe}
        for it in items:
            tag = _g(it, "hashtag", "hashtagName", "name")
            if not tag:
                continue
            tag = str(tag).lstrip("#").lower()
            views, posts = _g(it, "views", "viewCount", "videoViews"), _g(it, "posts", "publishCnt", "postCount")
            signal = _g(it, "momentum", "trendStage", "rank") or ""
            if norm(tag) in known or is_relevant(tag):
                res.discovered.append((tag, self.name, signal))
                kw = "#" + tag
                if views is not None:
                    res.obs.append(Obs(today.isoformat(), self.name, kw, "social_popularity", float(views), "AR",
                                       "vistas reportadas por TikTok", f"periodo={self.opts.get('period', '30')}d"))
                if posts is not None:
                    res.obs.append(Obs(today.isoformat(), self.name, kw, "social_mentions", float(posts), "AR",
                                       "videos publicados", ""))
        return res
