"""Tiny gazetteer of Chennai-region areas (English / Tamil / Hindi / Telugu spellings).
Used for (1) location extraction, (2) masking area names so the classifier learns the
*issue* and not the place, (3) duplicate logic (same issue + same area), (4) hotspot map."""
import re

AREAS = [
    {"key": "Tirupporur", "en": ["Tirupporur", "Thiruporur"], "ta": "திருப்போரூர்", "hi": "तिरुप्पोरूर", "te": "తిరుపోరూర్", "lat": 12.7255, "lon": 80.1892},
    {"key": "Chromepet", "en": ["Chromepet"], "ta": "குரோம்பேட்டை", "hi": "क्रोमपेट", "te": "క్రోమ్‌పేట్", "lat": 12.9516, "lon": 80.1462},
    {"key": "Tambaram", "en": ["Tambaram"], "ta": "தாம்பரம்", "hi": "ताम्बरम", "te": "తాంబరం", "lat": 12.9249, "lon": 80.1000},
    {"key": "Velachery", "en": ["Velachery"], "ta": "வேளச்சேரி", "hi": "वेलाचेरी", "te": "వేలచ్చేరి", "lat": 12.9815, "lon": 80.2180},
    {"key": "Ambattur", "en": ["Ambattur"], "ta": "அம்பத்தூர்", "hi": "अम्बत्तूर", "te": "అంబత్తూర్", "lat": 13.1143, "lon": 80.1548},
    {"key": "Perungalathur", "en": ["Perungalathur"], "ta": "பெருங்களத்தூர்", "hi": "पेरुंगलथूर", "te": "పెరుంగళత్తూర్", "lat": 12.9040, "lon": 80.0930},
    {"key": "Adyar", "en": ["Adyar"], "ta": "அடையாறு", "hi": "अडयार", "te": "అడయార్", "lat": 13.0012, "lon": 80.2565},
    {"key": "Guindy", "en": ["Guindy"], "ta": "கிண்டி", "hi": "गिंडी", "te": "గిండి", "lat": 13.0067, "lon": 80.2206},
    {"key": "Porur", "en": ["Porur"], "ta": "போரூர்", "hi": "पोरुर", "te": "పోరూర్", "lat": 13.0382, "lon": 80.1565},
    {"key": "Medavakkam", "en": ["Medavakkam"], "ta": "மேடவாக்கம்", "hi": "मेडवाक्कम", "te": "మేడవాక్కం", "lat": 12.9171, "lon": 80.1923},
    {"key": "Sholinganallur", "en": ["Sholinganallur"], "ta": "சோழிங்கநல்லூர்", "hi": "शोलिंगनल्लूर", "te": "శోళింగనల్లూరు", "lat": 12.9010, "lon": 80.2279},
    {"key": "Pallavaram", "en": ["Pallavaram"], "ta": "பல்லாவரம்", "hi": "पल्लावरम", "te": "పల్లావరం", "lat": 12.9675, "lon": 80.1491},
]

_ALIASES = []  # (alias_lower, key)
for a in AREAS:
    for n in a["en"] + [a["ta"], a["hi"], a["te"]]:
        _ALIASES.append((n.lower(), a["key"]))
_ALIASES.sort(key=lambda x: -len(x[0]))  # longest first
_PATTERN = re.compile("|".join(re.escape(n) for n, _ in _ALIASES))
_LOOKUP = dict(_ALIASES)
BY_KEY = {a["key"]: a for a in AREAS}


def find_area(text):
    m = _PATTERN.search(text.lower())
    return BY_KEY[_LOOKUP[m.group(0)]] if m else None


def mask_areas(text):
    return _PATTERN.sub(" area ", text.lower())
