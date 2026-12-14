"""Farmacias/retailers (exploratorio). Esta versión NO scrapea: solo verifica robots.txt
para decidir con criterio si es lícito leer cada sitio. Se activa en config cuando se defina."""
import yaml
import requests
from urllib import robotparser
from ..models import CollectResult
from .base import Collector


class Pharmacies(Collector):
    key = "pharmacies"
    name = "pharmacies"
    cadences = ("weekly",)

    def run(self, today):
        res = CollectResult(partial=True)
        comp = yaml.safe_load(open("config/competitors.yaml", encoding="utf-8"))
        for p in comp["pharmacies"]:
            if not p.get("domain"):
                res.notes.append(f'{p["name"]}: falta el dominio en config/competitors.yaml')
                continue
            rp = robotparser.RobotFileParser()
            try:
                rp.parse(requests.get(f'https://{p["domain"]}/robots.txt', timeout=15).text.splitlines())
                res.notes.append(f'{p["name"]}: lectura de home {"permitida" if rp.can_fetch("*", "/") else "NO permitida"} por robots.txt')
            except Exception as e:
                res.notes.append(f'{p["name"]}: no se pudo leer robots.txt ({str(e)[:60]})')
        res.notes.append("Lectura de productos nuevos/más vendidos pendiente de aprobación por sitio.")
        return res
