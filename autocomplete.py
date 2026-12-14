"""Autocompletado de Google (gl=ar, hl=es): descubre keywords nuevas. No da volumen."""
import requests
from ..models import CollectResult
from .base import Collector

URL = "https://suggestqueries.google.com/complete/search"


class Autocomplete(Collector):
    key = "autocomplete"
    name = "autocomplete"
    cadences = ("weekly",)

    def run(self, today):
        res = CollectResult()
        seeds = [k["t"] for k in self.universe if k.get("p")][: self.limit or self.opts.get("max_seeds", 40)]
        fails = 0
        for seed in seeds:
            for q in (seed, f"{seed} para"):
                try:
                    r = requests.get(URL, params={"client": "firefox", "hl": "es", "gl": "ar", "q": q},
                                     headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                    r.raise_for_status()
                    for rank, s in enumerate(r.json()[1], start=1):
                        res.discovered.append((s, "autocomplete", rank))
                    fails = 0
                except Exception as e:
                    fails += 1
                    res.notes.append(f"{q}: {str(e)[:80]}")
                self.sleep(1.0)
            if fails >= 5:
                res.partial = True
                break
        return res
