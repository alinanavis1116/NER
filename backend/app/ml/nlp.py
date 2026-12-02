"""Field-report classifier (NLP).

Character n-gram TF-IDF + logistic regression. Character n-grams work across scripts
(Latin, Devanagari, Assamese/Bengali) without a language-specific tokenizer, so a field
officer can type a note in English, Hindi, Assamese or Bengali and the platform still
suggests the incident type. The seed corpus below is small on purpose; extend it with
real, labelled reports to improve accuracy.
"""
from __future__ import annotations

import logging

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

log = logging.getLogger("ner.nlp")

INCIDENT_TYPES = ["landslide", "flood", "heavy_rain", "road_damage", "bridge_issue", "traffic"]

CORPUS: dict[str, list[str]] = {
    "landslide": [
        "landslide blocked the road near the hill bend",
        "mudslide and boulders fell on the highway",
        "huge rocks and debris on the road after the slope collapsed",
        "hill slope caved in and covered the road with mud",
        "big boulders rolled down the mountain and blocked the carriageway",
        "landslip at the cutting, road closed for vehicles",
        "भूस्खलन से सड़क बंद हो गई",
        "पहाड़ से मलबा और पत्थर सड़क पर गिरे",
        "पहाड़ी धंसने से रास्ता बंद है",
        "ভূমিস্খলনৰ বাবে পথ বন্ধ হৈ আছে",
        "পাহাড়ৰ শিল আৰু মাটি পথত পৰিছে",
        "ভূমিধসে রাস্তা আটকে গেছে",
        "পাহাড়ের মাটি ধসে রাস্তা বন্ধ",
    ],
    "flood": [
        "flood water over the road, vehicles cannot pass",
        "river overflowing and the road is submerged",
        "waterlogging and flooding on the low lying stretch",
        "the road is under water after the river breached its bank",
        "flash flood washed over the causeway",
        "बाढ़ का पानी सड़क पर आ गया है",
        "नदी का पानी सड़क पर भर गया",
        "सड़क पानी में डूब गई है",
        "বানপানীৰ পানী বাটত জমা হৈছে",
        "নদীৰ পানীয়ে পথ ডুবাই পেলাইছে",
        "বন্যার জলে রাস্তা ডুবে গেছে",
        "নদীর জল উপচে রাস্তায় উঠে এসেছে",
    ],
    "heavy_rain": [
        "very heavy rainfall and visibility is low",
        "continuous heavy rain since morning",
        "torrential downpour making the road slippery",
        "thunderstorm with strong rain and wind",
        "it is raining heavily and drivers are slowing down",
        "भारी बारिश हो रही है",
        "लगातार तेज बारिश से दृश्यता कम है",
        "तेज बारिश और आंधी चल रही है",
        "প্ৰবল বৰষুণ হৈ আছে",
        "অবিৰত বৰষুণত পথ পিচলা হৈছে",
        "ভারী বৃষ্টিতে রাস্তা পিচ্ছিল",
        "প্রবল বৃষ্টিতে দৃশ্যমানতা কম",
    ],
    "road_damage": [
        "large potholes and the road surface is broken",
        "the road caved in and a section was washed away",
        "cracks on the tarmac and part of the road is damaged",
        "road edge collapsed, only one lane is usable",
        "deep craters on the highway after the rains",
        "सड़क में बड़े गड्ढे और दरारें पड़ गई हैं",
        "सड़क का एक हिस्सा बह गया",
        "सड़क धंस गई है",
        "পথত ডাঙৰ গাঁত আৰু ফাট মেলিছে",
        "পথৰ এটা অংশ ধ্বংস হৈছে",
        "রাস্তায় বড় গর্ত ও ফাটল দেখা দিয়েছে",
        "রাস্তার একাংশ ভেঙে গেছে",
    ],
    "bridge_issue": [
        "bridge damaged with cracks on the bridge deck",
        "the bridge collapsed and vehicles cannot cross",
        "bridge approach washed away",
        "the culvert bridge is unsafe for heavy trucks",
        "bridge pillar is sinking and the bridge is closed",
        "पुल क्षतिग्रस्त हो गया है",
        "पुल टूट गया, वाहन नहीं जा सकते",
        "पुल की रेलिंग और स्लैब में दरार",
        "দলং ভাঙি গৈছে",
        "দলঙত ফাট মেলিছে, ভাৰী বাহন যাব নোৱাৰে",
        "সেতু ভেঙে পড়েছে",
        "সেতুতে ফাটল, ভারী গাড়ি চলতে পারছে না",
    ],
    "traffic": [
        "long traffic jam, vehicles stuck for hours",
        "heavy congestion at the checkpoint",
        "queue of trucks waiting near the market",
        "convoy stopped because of a jam on the highway",
        "vehicles are moving very slowly due to congestion",
        "भारी जाम लगा है",
        "गाड़ियों की लंबी कतार लगी है",
        "चेकपोस्ट पर ट्रकों का जाम",
        "যানজটত বাহনবোৰ আটকা পৰি আছে",
        "গাড়ীৰ দীঘলীয়া শাৰী লাগিছে",
        "যানজটে গাড়ি আটকে আছে",
        "ট্রাকের লম্বা লাইন লেগেছে",
    ],
}


class ReportClassifier:
    def __init__(self) -> None:
        self.pipeline = None

    def train(self) -> "ReportClassifier":
        texts: list[str] = []
        labels: list[str] = []
        for label, examples in CORPUS.items():
            texts.extend(examples)
            labels.extend([label] * len(examples))
        self.pipeline = make_pipeline(
            TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True, lowercase=True),
            LogisticRegression(C=20.0, max_iter=2000),
        )
        self.pipeline.fit(texts, labels)
        log.info("Report classifier trained on %d examples", len(texts))
        return self

    def classify(self, text: str) -> tuple[str, float]:
        """Return (incident_type, confidence 0..1)."""
        proba = self.pipeline.predict_proba([text])[0]
        idx = int(proba.argmax())
        return str(self.pipeline.classes_[idx]), float(proba[idx])
