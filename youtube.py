"""YouTube Data API v3. regionCode solo sesga resultados: NO segmenta por Argentina,
por eso los datos se guardan como UNSEGMENTED y no entran al score."""
import os
from datetime import timedelta
import requests
from ..models import CollectResult, Obs
from .base import Collector, CollectorError

API = "https://www.googleapis.com/youtube/v3"


class YouTube(Collector):
    key = "youtube"
    name = "youtube"
    cadences = ("daily",)
    env_required = ("YOUTUBE_API_KEY",)

    def run(self, today):
        key = os.environ["YOUTUBE_API_KEY"]
        pri = [k["t"] for k in self.universe if k.get("p")]
        n = self.limit or self.opts.get("keywords_per_day", 20)
        start = (today.toordinal() * n) % max(1, len(pri))  # rotación diaria para respetar la cuota
        todays = (pri[start:] + pri[:start])[:n]
        after = (today - timedelta(days=30)).isoformat() + "T00:00:00Z"
        res = CollectResult()
        for kw in todays:
            r = requests.get(f"{API}/search", params={"part": "id", "q": kw, "type": "video", "maxResults": 10,
                             "regionCode": "AR", "relevanceLanguage": "es", "publishedAfter": after, "key": key}, timeout=30)
            if r.status_code == 403:
                res.partial = True
                res.notes.append("Cuota diaria de YouTube agotada.")
                break
            if r.status_code != 200:
                raise CollectorError(f"YouTube {r.status_code}: {r.text[:150]}")
            ids = [i["id"]["videoId"] for i in r.json().get("items", []) if i.get("id", {}).get("videoId")]
            if not ids:
                continue
            v = requests.get(f"{API}/videos", params={"part": "statistics", "id": ",".join(ids), "key": key}, timeout=30)
            if v.status_code != 200:
                continue
            views = sum(int(i["statistics"].get("viewCount", 0)) for i in v.json().get("items", []))
            res.obs.append(Obs(today.isoformat(), self.name, kw, "social_popularity", views, "UNSEGMENTED",
                               "vistas de los 10 videos más relevantes del último mes", "regionCode=AR solo sesga"))
        return res
