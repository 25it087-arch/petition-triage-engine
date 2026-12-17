"""Core triage engine: language detect -> clean -> classify (department + urgency) -> summary -> duplicates.
Offline-friendly baseline: TF-IDF (char n-grams work across Tamil/Hindi/Telugu/English/Tanglish) + Logistic Regression.
Optional upgrade: set USE_EMBEDDINGS=1 to use multilingual sentence-transformers for duplicate search."""
import csv, json, os, re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union
from gazetteer import find_area, mask_areas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
REPORTS = os.path.join(ROOT, "reports")
URG_RANK = {"High": 0, "Medium": 1, "Low": 2}

# ---------------------------------------------------------------- language
TANGLISH_MARKERS = {"la", "irukku", "illa", "varala", "pannunga", "panni", "venum", "romba", "naala", "aaguthu",
                    "ah", "edunga", "kuppai", "thanni", "pallam", "vandi", "irukkanga", "nu", "ku", "aachu"}

def detect_language(text):
    c = {"ta": 0, "hi": 0, "te": 0, "latin": 0}
    for ch in text:
        o = ord(ch)
        if 0x0B80 <= o <= 0x0BFF: c["ta"] += 1
        elif 0x0900 <= o <= 0x097F: c["hi"] += 1
        elif 0x0C00 <= o <= 0x0C7F: c["te"] += 1
        elif ch.isalpha(): c["latin"] += 1
    top = max(c, key=c.get)
    if c[top] == 0: return "en"
    if top != "latin":
        return top if c["latin"] < c[top] else f"{top}+en"   # mixed script
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "tanglish" if len(words & TANGLISH_MARKERS) >= 2 else "en"

LANG_NAME = {"en": "English", "ta": "Tamil", "hi": "Hindi", "te": "Telugu", "tanglish": "Tanglish (Tamil+English)",
             "ta+en": "Tamil+English", "hi+en": "Hindi+English", "te+en": "Telugu+English"}

# ---------------------------------------------------------------- text cleaning
def normalize(text):
    t = mask_areas(text)                 # place names must not decide the department
    t = re.sub(r"\d+", "0", t)
    return re.sub(r"\s+", " ", t).strip()

def _make_clf(C=20):
    feats = make_union(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2),
        TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[^\s\.,!?।;:\"'()/]+"),
    )
    return make_pipeline(feats, LogisticRegression(C=C, max_iter=3000, class_weight="balanced"))

# ---------------------------------------------------------------- urgency rules (explainable)
HIGH_CUES = {
    "accident": ["accident", "injur", "விபத்து", "दुर्घटना", "ప్రమాదానికి", "ప్రమాదాలు"],
    "danger to life": ["danger", "dangerous", "ஆபத்து", "खतरा", "జान", "ప్రాణ", "abathu", "uyir", "जान", "may kill", "will die"],
    "fire / electrical hazard": ["sparking", "sparks", "spark", "live wire", "electric wire", "snapped", "தீப்பொறி", "बिजली का तार", "విద్యుత్ తీగ", "may catch fire", "pole near", "खंभा"],
    "open manhole / unsafe road": ["open manhole", "मैनहोल"],
    "medical emergency": ["emergency", "critical condition", "serious condition", "no doctor", "no oxygen", "breathing", "ambulance",
                          "அவசர", "इमरजेंसी", "गंभीर हालत", "అత్యవసర", "అంబులెన్స్", "chest pain", "doctor illa", "nurse yaarum illa"],
    "disease outbreak risk": ["outbreak", "disease", "contaminated", "fallen sick", "நோய் பரவும்", "बीमारी फैलने", "వ్యాధులు", "health hazard"],
    "crime / personal safety": ["chain snatching", "weapon", "knife", "knives", "threatening", "harass", "unsafe", "செயின் பறிப்பு",
                                "திருடர்கள்", "चेन स्नैचिंग", "గొలుసు దొంగతన", "దొంగతనాలు", "திருடுகிறார்கள்"],
    "vulnerable people affected": ["children and elderly", "small kids", "kids and old", "குழந்தைகள்", "बच्चे और बुजुर्ग", "పిల్లలు"],
}
DURATION = re.compile(r"(\d+)\s*(?:days?|weeks?|months?|நாட்க|நாள்|दिन|రోజుల|naal|month)", re.I)

def urgency_rules(text):
    low = text.lower()
    for reason, cues in HIGH_CUES.items():
        for c in cues:
            if c.lower() in low:
                return "High", f"Safety/health cue: {reason} (“{c}”)"
    m = DURATION.search(text)
    if m and int(m.group(1)) >= 3:
        return "Medium", f"Problem persisting {m.group(1)}+ {('days' if 'day' in m.group(0).lower() or 'நாட' in m.group(0) or 'दिन' in m.group(0) else 'units')}"
    return None, None


# ---------------------------------------------------------------- department keyword lexicon (multilingual prior)
DEPT_CUES = {
    "Water": ["water supply", "drinking water", "tap", "pipeline", "pipe burst", "water pressure", "water pipe", "thanni", "தண்ணீர்", "குடிநீர்", "நீர்", "पानी", "पाइपलाइन", "నీరు", "నీళ్లు", "తాగునీరు", "నీటి"],
    "Roads": ["road", "pothole", "manhole", "speed breaker", "tar road", "resurfac", "waterlogging", "சாலை", "குழி", "பள்ளம்", "सड़क", "गड्ढा", "मैनहोल", "రోడ్డు", "రహదారి", "గుంత"],
    "Electricity": ["power cut", "electric", "transformer", "voltage", "street light", "street lamp", "meter", "current", "pole", "மின்", "தெருவிளக்கு", "बिजली", "स्ट्रीट लाइट", "खंभा", "విద్యుత్", "కరెంటు", "దీపం", "దీపాలు"],
    "Sanitation": ["garbage", "kuppai", "dustbin", "sewage", "drain", "drainage", "sewer", "mosquito", "dead animal", "குப்பை", "கழிவுநீர்", "कचरा", "कूड़ेदान", "सीवर", "नाली", "चెత్త", "చెత్త", "మురుగు", "డ్రైనేజీ", "కాలువ"],
    "Health": ["hospital", "doctor", "ambulance", "medicine", "health centre", "phc", "clinic", "dengue", "patient", "nurse", "oxygen", "மருத்துவ", "மருந்து", "சுகாதார", "अस्पताल", "दवा", "स्वास्थ्य", "डॉक्टर", "ఆసుపత్రి", "మందులు", "ఆరోగ్య", "డాక్టర్", "అంబులెన్స్", "மருத்துவர்"],
    "Police": ["police", "theft", "thief", "chain snatching", "threaten", "harass", "drunk", "drinking", "robbery", "patrol", "beat box", "parked", "gambling", "போலீஸ்", "காவல்", "திருட", "செயின்", "தகராறு", "குடிபோதை", "पुलिस", "चोरी", "चेन", "झगड़ा", "जुआ", "పోలీసు", "పోలీసులు", "దొంగతన", "గొడవ", "గస్తీ"],
}

def dept_prior(text):
    low = text.lower()
    return np.array([sum(c.lower() in low for c in DEPT_CUES[d]) for d in sorted(DEPT_CUES)], dtype=float)

# ---------------------------------------------------------------- summary
def first_sentence(text, max_words=18):
    s = re.split(r"(?<=[.!?।])\s+", text.strip())[0]
    words = s.split()
    return " ".join(words[:max_words]) + ("…" if len(words) > max_words else "")

# ---------------------------------------------------------------- engine
class TriageEngine:
    def __init__(self, train_csv=None):
        self.train_csv = train_csv or os.path.join(DATA, "train.csv")
        self.dept_clf, self.urg_clf = _make_clf(), _make_clf()
        self.dup_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.use_emb, self._emb_model, self._emb_cache = False, None, {}
        self.dup_threshold = 0.55
        self._load_threshold()
        self.fit()
        if os.environ.get("USE_EMBEDDINGS") == "1":
            try:
                from sentence_transformers import SentenceTransformer
                self._emb_model = SentenceTransformer(os.environ.get("EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"))
                self.use_emb, self.dup_threshold = True, float(os.environ.get("EMB_THRESHOLD", 0.80))
            except Exception as e:
                print("Embeddings unavailable, using TF-IDF similarity:", e)

    def _load_threshold(self):
        p = os.path.join(REPORTS, "metrics.json")
        if os.path.exists(p):
            try: self.dup_threshold = json.load(open(p))["duplicates"]["best_threshold"]
            except Exception: pass

    def fit(self, rows=None):
        if rows is None:
            with open(self.train_csv, encoding="utf-8") as f: rows = list(csv.DictReader(f))
        X = [normalize(r["text"]) for r in rows]
        self.dept_clf.fit(X, [r["department"] for r in rows])
        self.urg_clf.fit(X, [r["urgency"] for r in rows])
        self.dup_vec.fit(X)
        self.departments = [str(c) for c in self.dept_clf.classes_]

    # ---- classification
    def analyze(self, text):
        norm = normalize(text)
        dp = self.dept_clf.predict_proba([norm])[0]
        pr = dept_prior(text)                      # blend ML with keyword evidence (helps unseen wording / low-resource langs)
        if pr.sum() > 0:
            dp = 0.5 * dp + 0.5 * (pr / pr.sum())
        order = np.argsort(-dp)
        dept, conf = self.departments[order[0]], float(dp[order[0]])
        up = self.urg_clf.predict_proba([norm])[0]
        ml_label = str(self.urg_clf.classes_[int(np.argmax(up))])
        rule_label, rule_reason = urgency_rules(text)
        if rule_label == "High":
            urgency, reason, source = "High", rule_reason, "rules"
        elif ml_label == "High":
            urgency, source = "High", "model"
            reason = f"Wording is similar to past high-priority petitions (confidence {up.max():.0%})"
        elif rule_label == "Medium" and ml_label == "Low":
            urgency, reason, source = "Medium", rule_reason, "rules"
        else:
            urgency, source = ml_label, "model"
            reason = ("Ongoing service disruption without a safety cue" if ml_label == "Medium"
                      else "Routine / service-quality request, no safety cue found")
        area = find_area(text)
        loc = area["key"] if area else None
        lang = detect_language(text)
        sent = first_sentence(text)
        summary_en = f"{dept} complaint{(' from ' + loc) if loc else ''} — {urgency} urgency"
        return {
            "language": lang, "language_name": LANG_NAME.get(lang, lang),
            "department": dept, "department_confidence": round(conf, 3),
            "top_departments": [{"department": self.departments[i], "p": round(float(dp[i]), 3)} for i in order[:3]],
            "urgency": urgency, "urgency_reason": reason, "urgency_source": source,
            "urgency_probs": {str(c): round(float(p), 3) for c, p in zip(self.urg_clf.classes_, up)},
            "location": loc, "summary": sent, "summary_en": summary_en,
        }

    # ---- duplicates
    def _vec(self, texts):
        norm = [normalize(t) for t in texts]
        if self.use_emb:
            new = [t for t in norm if t not in self._emb_cache]
            if new:
                for t, v in zip(new, self._emb_model.encode(new, normalize_embeddings=True)): self._emb_cache[t] = v
            return np.vstack([self._emb_cache[t] for t in norm])
        return self.dup_vec.transform(norm)

    def similarity(self, a_texts, b_texts):
        A, B = self._vec(a_texts), self._vec(b_texts)
        S = A @ B.T
        return S.toarray() if hasattr(S, "toarray") else np.asarray(S)

    @staticmethod
    def combine(sim, loc_a, loc_b):
        """Repeat-complaint score = text similarity + bonus when both petitions name the same area."""
        return min(1.0, float(sim) + (0.2 if loc_a and loc_a == loc_b else 0.0))

    def find_duplicates(self, text, department, location, candidates, k=3):
        pool = [c for c in candidates if c["department"] == department
                and not (location and c.get("location") and c["location"] != location)]
        if not pool: return []
        sims = self.similarity([text], [c["text"] for c in pool])[0]
        sims = [self.combine(s, location, c.get("location")) for s, c in zip(sims, pool)]
        out = []
        for c, s in sorted(zip(pool, sims), key=lambda x: -x[1])[:k]:
            if s >= self.dup_threshold:
                out.append({"id": c["id"], "score": round(float(s), 3), "text": c["text"],
                            "location": c.get("location"), "reason": f"Same department ({department})"
                            + (f", same area ({location})" if location and c.get("location") == location else "")
                            + f", text similarity {s:.0%}"})
        return out
