from datetime import datetime

import numpy as np

from app.ml.anomaly import TelemetryAnomalyModel
from app.ml.nlp import ReportClassifier
from app.ml.risk_model import RiskModel, positive_class_values
from app.services import geo, i18n
from app.services.weather import IST, WeatherService, parse_open_meteo, simulate
from tests.helpers import demo_graph


def test_geo_projection_roundtrip():
    coords = geo.make_curve((91.0, 26.0), (92.0, 25.5), 3)
    lng, lat, _ = geo.point_at_fraction(coords, 0.4)
    frac, off = geo.project_on_polyline(coords, (lng, lat))
    assert off < 0.2 and abs(frac - 0.4) < 0.02
    assert geo.haversine_km((91.7362, 26.1445), (91.8933, 25.5788)) > 60


def test_i18n_all_languages_render():
    for kind in ("blocked", "high_risk", "delay", "anomaly"):
        out = i18n.render_all(kind, {"road": "Imphal – Silchar", "risk": 82, "cause": "landslide", "vehicle": "AS01 GC 4821", "delay": 3.5, "cargo": "medicines"})
        assert set(out) == set(i18n.LANGUAGES)
        for lang, msg in out.items():
            assert msg["title"] and "{" not in msg["message"]
    hi = i18n.render("blocked", {"road": "X", "cause": "landslide"}, "hi")
    assert "भूस्खलन" in hi["message"]
    assert i18n.render("blocked", {"road": "X", "cause": "flood"}, "xx")["title"] == "Road blocked"


def test_weather_parse_and_simulate():
    now = datetime(2026, 9, 20, 15, 30, tzinfo=IST)
    times = [f"2026-09-{d:02d}T{h:02d}:00" for d in (19, 20, 21, 22) for h in range(24)]
    payload = {"hourly": {"time": times, "precipitation": [1.0] * len(times)}}
    w = parse_open_meteo(payload, now)
    assert w.rain_24h == 24.0 and w.rain_48h_forecast == 48.0
    g = demo_graph()
    svc = WeatherService("simulated")
    res = svc.get_all(list(g.hubs.values()))
    assert len(res) == len(g.hubs) and all(v.source == "simulated" for v in res.values())
    assert svc.source == "simulated"


def test_live_failure_falls_back():
    svc = WeatherService("live", 60)
    svc._fetch_live = lambda hubs: (_ for _ in ()).throw(RuntimeError("offline"))
    g = demo_graph()
    res = svc.get_all(list(g.hubs.values()))
    assert all(v.source == "simulated" for v in res.values())


def test_risk_model_behaves_sensibly():
    m = RiskModel().train(4000)
    hill_dry = [0, 0, 11, 0.85, 0, 0.5, 0.6, 0.55, 0, 1]
    hill_wet = [90, 60, 11, 0.85, 0, 0.5, 0.6, 0.55, 0, 1]
    p, factors = m.predict_and_explain(np.array([hill_dry, hill_wet]))
    assert p[1] > p[0] + 0.3
    assert factors[1] and factors[1][0]["feature"] in {"rain_24h", "landslide_susceptibility", "rain_48h_forecast"}
    assert m.metrics["auc"] > 0.7


def test_shap_shape_normalisation():
    a = np.zeros((4, 10))
    assert positive_class_values([a, a]).shape == (4, 10)
    assert positive_class_values(np.zeros((4, 10, 2))).shape == (4, 10)
    assert positive_class_values(a).shape == (4, 10)


def test_nlp_and_anomaly():
    nlp = ReportClassifier().train()
    assert nlp.classify("big landslide near the bend, road is blocked")[0] == "landslide"
    assert nlp.classify("सड़क पर भूस्खलन हुआ है")[0] == "landslide"
    an = TelemetryAnomalyModel().train()
    assert an.is_anomalous(0, 40, 0.1, 120) and not an.is_anomalous(35, 40, 0.2, 3)
