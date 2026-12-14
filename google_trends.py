"""Google Trends (interés relativo, geo=AR) vía pytrends (no oficial; puede ser bloqueado desde la nube).
Cada lote incluye una keyword ancla y se guarda índice = kw/ancla*100 en cada fecha, de modo que
los valores sean comparables entre lotes, ventanas de tiempo y corridas. NO es cantidad de búsquedas."""
import random
from ..models import CollectResult, Obs
from .base import Collector

UNIT = "% del interés de la keyword ancla"


def parse_frame(df, kws, anchor, source="google_trends"):
    """df: DataFrame de pytrends (índice = fecha, columnas = keywords + isPartial)."""
    obs = []
    if df is None or df.empty or anchor not in df.columns:
        return obs
    if "isPartial" in df.columns:
        df = df[df["isPartial"].astype(str).str.lower() != "true"]
    for kw in kws:
        if kw == anchor or kw not in df.columns:
            continue
        for ts, row in df.iterrows():
            a = float(row[anchor])
            if a <= 0:
                continue
            obs.append(Obs(ts.date().isoformat(), source, kw, "interest_index", round(float(row[kw]) / a * 100, 2),
                           "AR", UNIT, f"ancla={anchor}"))
    return obs


class _Base(Collector):
    name = "google_trends"
    timeframe = "today 5-y"

    def select(self):
        raise NotImplementedError

    def run(self, today):
        from pytrends.request import TrendReq
        t = self.cfg["trends"]
        anchor = t["anchor"]
        kws = [k for k in self.select() if k != anchor]
        res = CollectResult()
        fails = 0
        for i in range(0, len(kws), t["batch_size"]):
            batch = kws[i:i + t["batch_size"]]
            ok = False
            for attempt in range(1, 4):
                try:
                    pt = TrendReq(hl="es-AR", tz=180, timeout=(5, 30))
                    pt.build_payload(batch + [anchor], timeframe=self.timeframe, geo="AR")
                    res.obs += parse_frame(pt.interest_over_time(), batch, anchor)
                    ok = True
                    break
                except Exception as e:  # 429 / bloqueo / cambios del endpoint
                    res.notes.append(f"lote {batch}: intento {attempt} falló: {str(e)[:120]}")
                    self.sleep(30 * attempt + random.uniform(0, 10))
            fails = 0 if ok else fails + 1
            if fails >= t["max_consecutive_failures"]:
                res.partial = True
                res.notes.append("Google bloqueó las consultas; se corta la corrida y lo no consultado queda sin dato.")
                break
            self.sleep(t["sleep_seconds"] + random.uniform(0, 4))
        if not res.obs:
            res.partial = True
        return res


class GoogleTrendsDaily(_Base):
    key = "google_trends_daily"
    cadences = ("daily",)
    timeframe = "today 1-m"

    def select(self):
        pri = [k["t"] for k in self.universe if k.get("p")]
        n = self.limit or self.opts.get("top_keywords", 30)
        return pri[:n]


class GoogleTrendsWeekly(_Base):
    key = "google_trends_weekly"
    cadences = ("weekly",)
    timeframe = "today 5-y"

    def select(self):
        return self.keywords()
