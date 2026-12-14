"""Modelo de datos. Cada observación lleva un tipo de métrica explícito para que
volumen, índice, popularidad social, menciones y engagement NUNCA se mezclen."""
from dataclasses import dataclass, field
from datetime import date
import unicodedata

METRIC_TYPES = (
    "search_volume",      # búsquedas mensuales (real o estimado, ej. Keyword Planner)
    "interest_index",     # índice relativo de popularidad (ej. Google Trends); NO es cantidad
    "social_popularity",  # popularidad en redes (vistas, seguidores, etc.)
    "social_mentions",    # cantidad de publicaciones/menciones
    "engagement",         # interacción (% o similar)
    "competition_index",  # competencia publicitaria 0-100 (Keyword Planner)
    "own_data",           # datos propios (GA4, Shopify)
)
# AR = la fuente segmenta por Argentina. UNSEGMENTED = no segmenta: se guarda pero
# se excluye del score y se rotula en el dashboard.
GEO_VALUES = ("AR", "UNSEGMENTED")


class GeoError(ValueError):
    pass


def norm(text: str) -> str:
    """Minúsculas y sin acentos, para comparar términos."""
    t = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(c for c in t if not unicodedata.combining(c))


@dataclass
class Obs:
    date: str
    source: str
    keyword: str
    metric_type: str
    value: float
    geo: str = "AR"
    unit: str = ""
    note: str = ""

    def __post_init__(self):
        if self.metric_type not in METRIC_TYPES:
            raise ValueError(f"metric_type inválido: {self.metric_type}")
        if self.geo not in GEO_VALUES:
            raise GeoError(f"geo '{self.geo}' no permitido (solo AR o UNSEGMENTED)")
        date.fromisoformat(self.date)
        self.keyword = self.keyword.strip().lower()
        self.value = float(self.value)

    def key(self):
        return (self.date, self.source, self.keyword, self.metric_type, self.geo)


@dataclass
class CollectResult:
    obs: list = field(default_factory=list)
    discovered: list = field(default_factory=list)  # [(term, source, signal)]
    notes: list = field(default_factory=list)
    partial: bool = False
