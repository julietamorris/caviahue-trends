"""Google Ads · Keyword Planner (volumen mensual real/estimado en Argentina, últimos 12 meses).
Requiere acceso a la API de Google Ads (developer token) y credenciales OAuth."""
import os
from datetime import date
from ..models import CollectResult, Obs
from .base import Collector, CollectorError

ARGENTINA = "geoTargetConstants/2032"
SPANISH = "languageConstants/1003"
MONTHS = {m: i for i, m in enumerate(["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST",
                                      "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"], start=1)}


class KeywordPlanner(Collector):
    key = "keyword_planner"
    name = "keyword_planner"
    cadences = ("monthly",)
    env_required = ("GOOGLE_ADS_DEVELOPER_TOKEN", "GOOGLE_ADS_CLIENT_ID", "GOOGLE_ADS_CLIENT_SECRET",
                    "GOOGLE_ADS_REFRESH_TOKEN", "GOOGLE_ADS_CUSTOMER_ID")

    def run(self, today):
        from google.ads.googleads.client import GoogleAdsClient
        conf = {"developer_token": os.environ["GOOGLE_ADS_DEVELOPER_TOKEN"],
                "client_id": os.environ["GOOGLE_ADS_CLIENT_ID"],
                "client_secret": os.environ["GOOGLE_ADS_CLIENT_SECRET"],
                "refresh_token": os.environ["GOOGLE_ADS_REFRESH_TOKEN"], "use_proto_plus": True}
        if os.environ.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID"):
            conf["login_customer_id"] = os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"]
        client = GoogleAdsClient.load_from_dict(conf)
        svc = client.get_service("KeywordPlanIdeaService")
        res = CollectResult()
        kws = self.keywords()
        for i in range(0, len(kws), 500):
            req = client.get_type("GenerateKeywordHistoricalMetricsRequest")
            req.customer_id = os.environ["GOOGLE_ADS_CUSTOMER_ID"].replace("-", "")
            req.keywords.extend(kws[i:i + 500])
            req.geo_target_constants.append(ARGENTINA)
            req.language = SPANISH
            req.keyword_plan_network = client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH
            try:
                resp = svc.generate_keyword_historical_metrics(request=req)
            except Exception as e:
                raise CollectorError(f"Keyword Planner: {str(e)[:200]}")
            for r in resp.results:
                kw = r.text
                m = r.keyword_metrics
                for mv in m.monthly_search_volumes:
                    mon = MONTHS.get(mv.month.name)
                    if mon and mv.monthly_searches is not None:
                        res.obs.append(Obs(date(mv.year, mon, 1).isoformat(), self.name, kw, "search_volume",
                                           mv.monthly_searches, "AR", "búsquedas/mes", "Argentina · Google Search"))
                if m.competition_index is not None:
                    res.obs.append(Obs(date(today.year, today.month, 1).isoformat(), self.name, kw,
                                       "competition_index", m.competition_index, "AR", "0-100", "competencia publicitaria"))
        if not res.obs:
            res.partial = True
            res.notes.append("Sin volúmenes: revisar acceso/nivel de la API o si la cuenta devuelve rangos.")
        return res
