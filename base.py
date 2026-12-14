import os
import time
from ..models import CollectResult


class CollectorError(Exception):
    pass


class Collector:
    key = ""              # clave en config.yaml (sources.<key>)
    name = ""             # valor del campo 'source' en los datos
    cadences = ("daily",)  # daily | midweek | weekly | monthly
    env_required = ()
    limit = None          # para el chequeo de conexiones: limita cantidad de consultas

    def __init__(self, cfg, universe, limit=None):
        self.cfg, self.universe, self.limit = cfg, universe, limit
        self.opts = cfg["sources"].get(self.key, {})

    def enabled(self):
        return bool(self.opts.get("enabled", False))

    def missing_env(self):
        return [e for e in self.env_required if not os.environ.get(e)]

    def run(self, today) -> CollectResult:  # pragma: no cover
        raise NotImplementedError

    def keywords(self, only_priority=False):
        ks = [k["t"] for k in self.universe if not only_priority or k.get("p")]
        return ks[: self.limit] if self.limit else ks

    @staticmethod
    def sleep(seconds):
        time.sleep(seconds)
