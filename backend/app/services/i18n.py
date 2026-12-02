"""Multilingual alert rendering.

Supported languages: English (en), Hindi (hi), Assamese (as), Bengali (bn).
Add a language by adding one entry to each dictionary below.
NOTE: have the translations reviewed by native speakers before an operational roll-out.
"""
from __future__ import annotations

LANGUAGES = {"en": "English", "hi": "हिन्दी", "as": "অসমীয়া", "bn": "বাংলা"}
DEFAULT_LANG = "en"

CAUSES: dict[str, dict[str, str]] = {
    "en": {
        "landslide": "landslide",
        "flood": "flooding",
        "heavy_rain": "heavy rainfall",
        "road_damage": "road damage",
        "bridge_issue": "a bridge problem",
        "traffic": "heavy congestion",
        "weather_terrain": "weather and terrain conditions",
    },
    "hi": {
        "landslide": "भूस्खलन",
        "flood": "बाढ़",
        "heavy_rain": "भारी बारिश",
        "road_damage": "सड़क क्षति",
        "bridge_issue": "पुल की समस्या",
        "traffic": "भारी जाम",
        "weather_terrain": "मौसम और भू-भाग की स्थिति",
    },
    "as": {
        "landslide": "ভূমিস্খলন",
        "flood": "বানপানী",
        "heavy_rain": "প্ৰবল বৰষুণ",
        "road_damage": "পথৰ ক্ষতি",
        "bridge_issue": "দলঙৰ সমস্যা",
        "traffic": "যানজট",
        "weather_terrain": "বতৰ আৰু ভূ-খণ্ডৰ অৱস্থা",
    },
    "bn": {
        "landslide": "ভূমিধস",
        "flood": "বন্যা",
        "heavy_rain": "ভারী বৃষ্টি",
        "road_damage": "সড়কের ক্ষতি",
        "bridge_issue": "সেতুর সমস্যা",
        "traffic": "তীব্র যানজট",
        "weather_terrain": "আবহাওয়া ও ভূপ্রকৃতির অবস্থা",
    },
}

CARGO: dict[str, dict[str, str]] = {
    "en": {"medicines": "medicines", "food": "food supplies", "agricultural": "agricultural produce", "construction": "construction material"},
    "hi": {"medicines": "दवाइयाँ", "food": "खाद्य सामग्री", "agricultural": "कृषि उपज", "construction": "निर्माण सामग्री"},
    "as": {"medicines": "ঔষধ", "food": "খাদ্যসামগ্ৰী", "agricultural": "কৃষিজাত সামগ্ৰী", "construction": "নিৰ্মাণ সামগ্ৰী"},
    "bn": {"medicines": "ওষুধ", "food": "খাদ্যসামগ্রী", "agricultural": "কৃষিপণ্য", "construction": "নির্মাণসামগ্রী"},
}

TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "blocked": {
        "en": {"title": "Road blocked", "message": "{road} is blocked due to {cause}. Use the suggested alternate route."},
        "hi": {"title": "सड़क बंद", "message": "{cause} के कारण {road} बंद है। सुझाया गया वैकल्पिक मार्ग अपनाएं।"},
        "as": {"title": "পথ বন্ধ", "message": "{cause}ৰ বাবে {road} বন্ধ হৈ আছে। প্ৰস্তাৱিত বিকল্প পথ ব্যৱহাৰ কৰক।"},
        "bn": {"title": "রাস্তা বন্ধ", "message": "{cause}-এর কারণে {road} বন্ধ রয়েছে। প্রস্তাবিত বিকল্প পথ ব্যবহার করুন।"},
    },
    "high_risk": {
        "en": {"title": "High disruption risk", "message": "{road} has a {risk}% chance of disruption in the next 24 hours ({cause}). Avoid non-essential movement."},
        "hi": {"title": "बाधा का उच्च जोखिम", "message": "{road} पर अगले 24 घंटों में बाधा की {risk}% संभावना है ({cause})। गैर-जरूरी आवाजाही से बचें।"},
        "as": {"title": "বাধাৰ উচ্চ আশংকা", "message": "পৰৱৰ্তী 24 ঘণ্টাত {road}ত বাধাৰ {risk}% সম্ভাৱনা আছে ({cause})। অপ্ৰয়োজনীয় যাতায়াত এৰাই চলক।"},
        "bn": {"title": "বিঘ্নের উচ্চ ঝুঁকি", "message": "আগামী 24 ঘণ্টায় {road}-এ বিঘ্ন ঘটার {risk}% সম্ভাবনা আছে ({cause})। অপ্রয়োজনীয় চলাচল এড়িয়ে চলুন।"},
    },
    "delay": {
        "en": {"title": "Delivery delayed", "message": "Vehicle {vehicle} carrying {cargo} is delayed by about {delay} hours. Check the alternate route."},
        "hi": {"title": "आपूर्ति में देरी", "message": "वाहन {vehicle} ({cargo}) लगभग {delay} घंटे देरी से चल रहा है। वैकल्पिक मार्ग देखें।"},
        "as": {"title": "যোগানত পলম", "message": "{vehicle} বাহনটো ({cargo}) প্ৰায় {delay} ঘণ্টা পলমকৈ আছে। বিকল্প পথ চাওক।"},
        "bn": {"title": "সরবরাহে বিলম্ব", "message": "যান {vehicle} ({cargo}) প্রায় {delay} ঘণ্টা দেরিতে চলছে। বিকল্প পথ দেখুন।"},
    },
    "anomaly": {
        "en": {"title": "Vehicle anomaly", "message": "Vehicle {vehicle} shows unusual movement (stopped or off route). Please verify with the driver."},
        "hi": {"title": "वाहन में असामान्य गतिविधि", "message": "वाहन {vehicle} की गति असामान्य है (रुका हुआ या मार्ग से हटा हुआ)। कृपया चालक से पुष्टि करें।"},
        "as": {"title": "বাহনৰ অস্বাভাৱিক গতিবিধি", "message": "{vehicle} বাহনটোৰ গতিবিধি অস্বাভাৱিক (ৰৈ আছে বা পথৰ বাহিৰত)। অনুগ্ৰহ কৰি চালকৰ সৈতে নিশ্চিত কৰক।"},
        "bn": {"title": "যানবাহনের অস্বাভাবিক গতিবিধি", "message": "যান {vehicle}-এর গতিবিধি অস্বাভাবিক (থেমে আছে বা পথ থেকে সরে গেছে)। অনুগ্রহ করে চালকের সঙ্গে যাচাই করুন।"},
    },
}


def render(kind: str, params: dict, lang: str = DEFAULT_LANG) -> dict[str, str]:
    """Render one alert in one language. Unknown languages fall back to English."""
    lang = lang if lang in LANGUAGES else DEFAULT_LANG
    tpl = TEMPLATES[kind][lang]
    values = {
        "road": params.get("road", ""),
        "risk": params.get("risk", ""),
        "vehicle": params.get("vehicle", ""),
        "delay": params.get("delay", ""),
        "cause": CAUSES[lang].get(params.get("cause") or "weather_terrain", CAUSES[lang]["weather_terrain"]),
        "cargo": CARGO[lang].get(params.get("cargo") or "", params.get("cargo") or ""),
    }
    return {"title": tpl["title"], "message": tpl["message"].format(**values)}


def render_all(kind: str, params: dict) -> dict[str, dict[str, str]]:
    return {lang: render(kind, params, lang) for lang in LANGUAGES}
