"""Google Analytics 4 (datos propios): sesiones orgánicas y productos comprados (7 días).
Requiere una cuenta de servicio con rol Lector en la propiedad GA4."""
import json
import os
from ..models import CollectResult, Obs
from .base import Collector


class GA4(Collector):
    key = "ga4"
    name = "ga4"
    cadences = ("daily",)
    env_required = ("GA4_PROPERTY_ID", "GA4_SERVICE_ACCOUNT_JSON")

    def run(self, today):
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest, FilterExpression, Filter
        client = BetaAnalyticsDataClient.from_service_account_info(json.loads(os.environ["GA4_SERVICE_ACCOUNT_JSON"]))
        prop = f'properties/{os.environ["GA4_PROPERTY_ID"]}'
        res = CollectResult()
        day = today.isoformat()
        r = client.run_report(RunReportRequest(property=prop, date_ranges=[DateRange(start_date="yesterday", end_date="yesterday")],
                              metrics=[Metric(name="sessions")], dimensions=[Dimension(name="sessionDefaultChannelGroup")]))
        for row in r.rows:
            res.obs.append(Obs(day, self.name, f"ga4:sesiones {row.dimension_values[0].value.lower()}", "own_data",
                               float(row.metric_values[0].value), "AR", "sesiones/día", "ayer"))
        try:
            r = client.run_report(RunReportRequest(property=prop, date_ranges=[DateRange(start_date="7daysAgo", end_date="yesterday")],
                                  metrics=[Metric(name="itemsPurchased")], dimensions=[Dimension(name="itemName")], limit=50))
            for row in r.rows:
                res.obs.append(Obs(day, self.name, f"producto:{row.dimension_values[0].value.lower()}", "own_data",
                                   float(row.metric_values[0].value), "AR", "unidades vendidas, 7 días", "GA4 ecommerce"))
        except Exception as e:
            res.notes.append(f"Productos comprados no disponibles (¿eventos de ecommerce en GA4?): {str(e)[:100]}")
            res.partial = True
        return res
