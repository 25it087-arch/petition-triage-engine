"""Seeded synthetic petition generator (NO real citizen data).
Run:  python data/generate_dataset.py
Outputs (data/): petitions.csv, train.csv, test_heldout.csv, hard_test.csv, duplicate_pairs.csv

Design choices (explain these to the judges):
 * 6 departments x 3 urgency levels x 5 language styles (English, Tamil, Hindi, Telugu, Tanglish code-mixed)
 * Test set holds out WHOLE TEMPLATES (unseen wording), not just random rows -> no leakage
 * hard_test.csv = 36 hand-written, messy, realistic petitions (typos, short, mixed language)
 * duplicate_pairs.csv = labelled positives (same issue + same area, re-worded) and negatives
"""
import csv, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from gazetteer import AREAS

SEED = 42
DEPTS = ["Water", "Roads", "Electricity", "Sanitation", "Health", "Police"]
H, M, L = "High", "Medium", "Low"

T = {"en": {}, "ta": {}, "hi": {}, "te": {}, "tl": {}}

T["en"]["Water"] = [
 (H, "There has been no drinking water supply in {area} for {n} days. Children and elderly residents are suffering badly. Please act immediately."),
 (H, "Contaminated, foul-smelling water is coming from the taps in {area}. Several residents have fallen sick. This is an emergency."),
 (M, "A water pipeline has burst on the main street in {area} and water has been wasted for {n} days."),
 (M, "Water supply in {area} is irregular and comes only for 20 minutes every alternate day."),
 (L, "Water pressure in {area} is low in the mornings. Kindly look into it."),
 (L, "Requesting a new public water tap near the bus stop in {area}."),
]
T["en"]["Roads"] = [
 (H, "A huge pothole on the main road in {area} caused an accident yesterday and a two-wheeler rider was injured. Repair it urgently."),
 (H, "An open manhole without a cover on the road in {area} is a serious danger to pedestrians, especially at night."),
 (M, "The road in {area} has been damaged for {n} months and needs resurfacing."),
 (M, "Waterlogging after rain on the road in {area} makes it difficult for vehicles to pass."),
 (L, "The speed breaker near the school in {area} needs fresh paint markings."),
 (L, "Requesting a new tar road for the inner lane in {area}."),
]
T["en"]["Electricity"] = [
 (H, "A live electric wire has snapped and fallen on the street in {area}. There is a danger to life. Immediate action needed."),
 (H, "The transformer in {area} is sparking and smoking. It may catch fire. Please send a team right away."),
 (M, "There have been frequent power cuts in {area} for the last {n} days."),
 (M, "Voltage fluctuation in {area} is damaging household appliances."),
 (L, "The street light near the park in {area} is not working."),
 (L, "Requesting replacement of my faulty electricity meter in {area}."),
]
T["en"]["Sanitation"] = [
 (H, "Sewage is overflowing onto the road in {area} and there is a risk of disease outbreak. Please clear it urgently."),
 (H, "A dead animal has been lying on the road in {area} for two days and is a serious health hazard."),
 (M, "Garbage has not been collected in {area} for {n} days and it is stinking."),
 (M, "The open drain in {area} is clogged with plastic waste and breeding mosquitoes."),
 (L, "The public dustbin near the market in {area} is full, kindly empty it."),
 (L, "Requesting more dustbins in the park at {area}."),
]
T["en"]["Health"] = [
 (H, "There is no doctor in the emergency ward of the government hospital in {area}. Patients are in critical condition."),
 (H, "No ambulance has arrived for over an hour in {area} for a patient with chest pain. This is an emergency."),
 (M, "Medicines have not been available at the primary health centre in {area} for {n} days."),
 (M, "Dengue cases are rising in {area} and fogging has not been done."),
 (L, "The waiting hall at the health centre in {area} has no seating."),
 (L, "Requesting extended timings for the government clinic in {area}."),
]
T["en"]["Police"] = [
 (H, "Chain snatching incidents are happening at night in {area}. Women feel unsafe. Police patrol is needed immediately."),
 (H, "A group is threatening and harassing residents with weapons in {area}. Please send police at once."),
 (M, "Some people create trouble after drinking on a street in {area} every night."),
 (M, "Two-wheeler thefts have increased in {area} in the last {n} weeks."),
 (L, "Vehicles are parked wrongly near the junction in {area} causing minor inconvenience."),
 (L, "Requesting a police beat box at the park in {area}."),
]

T["ta"] = {
 "Water": [(H, "{area} பகுதியில் {n} நாட்களாக குடிநீர் வரவில்லை. குழந்தைகள் மற்றும் முதியவர்கள் மிகவும் சிரமப்படுகிறார்கள். உடனடியாக நடவடிக்கை எடுக்கவும்."),
           (M, "{area} தெருவில் குடிநீர் குழாயில் உடைப்பு ஏற்பட்டு தண்ணீர் வீணாகிறது."),
           (L, "{area} பகுதியில் குடிநீர் அழுத்தம் குறைவாக உள்ளது. தயவுசெய்து சரிசெய்யவும்.")],
 "Roads": [(H, "{area} முக்கிய சாலையில் பெரிய பள்ளம் உள்ளது. நேற்று இருசக்கர வாகனம் விபத்துக்குள்ளானது. உடனடியாக சரிசெய்யவும்."),
           (M, "{area} சாலை {n} மாதங்களாக சேதமடைந்து உள்ளது."),
           (L, "{area} தெருவில் சாலை மேடு பள்ளமாக உள்ளது, புதிய சாலை அமைக்க வேண்டும்.")],
 "Electricity": [(H, "{area} பகுதியில் மின்கம்பி அறுந்து தெருவில் விழுந்துள்ளது. உயிருக்கு ஆபத்து உள்ளது. உடனடியாக நடவடிக்கை தேவை."),
           (M, "{area} பகுதியில் {n} நாட்களாக அடிக்கடி மின்வெட்டு ஏற்படுகிறது."),
           (L, "{area} தெருவில் தெருவிளக்கு எரியவில்லை.")],
 "Sanitation": [(H, "{area} பகுதியில் கழிவுநீர் தெருவில் பெருக்கெடுத்து ஓடுகிறது. நோய் பரவும் அபாயம் உள்ளது."),
           (M, "{area} தெருவில் {n} நாட்களாக குப்பை அள்ளப்படவில்லை."),
           (L, "{area} அருகில் குப்பைத் தொட்டி நிரம்பி உள்ளது, மாற்றித் தரவும்.")],
 "Health": [(H, "{area} அரசு மருத்துவமனையில் அவசர சிகிச்சைக்கு மருத்துவர் இல்லை. நோயாளிகள் ஆபத்தான நிலையில் உள்ளனர்."),
           (M, "{area} ஆரம்ப சுகாதார நிலையத்தில் மருந்துகள் கிடைப்பதில்லை."),
           (L, "{area} சுகாதார நிலையத்தில் காத்திருப்பு அறையில் இருக்கைகள் இல்லை.")],
 "Police": [(H, "{area} பகுதியில் இரவு நேரத்தில் பெண்களிடம் செயின் பறிப்பு நடக்கிறது. உடனடியாக காவல் ரோந்து தேவை."),
           (M, "{area} தெருவில் இரவில் குடிபோதையில் சிலர் தகராறு செய்கிறார்கள்."),
           (L, "{area} அருகில் வாகனங்கள் தவறான இடத்தில் நிறுத்தப்படுகின்றன.")],
}
T["hi"] = {
 "Water": [(H, "{area} में {n} दिनों से पीने का पानी नहीं आ रहा है। बच्चे और बुजुर्ग बहुत परेशान हैं। कृपया तुरंत कार्रवाई करें।"),
           (M, "{area} में पानी की पाइपलाइन टूट गई है और पानी बर्बाद हो रहा है।"),
           (L, "{area} में पानी का दबाव कम है, कृपया ठीक करवाएँ।")],
 "Roads": [(H, "{area} की मुख्य सड़क पर बड़ा गड्ढा है। कल एक बाइक सवार दुर्घटना का शिकार हुआ। तुरंत मरम्मत करें।"),
           (M, "{area} की सड़क {n} महीनों से टूटी हुई है।"),
           (L, "{area} की गली में सड़क ऊबड़-खाबड़ है, नई सड़क बनवाई जाए।")],
 "Electricity": [(H, "{area} में बिजली का तार टूटकर सड़क पर गिरा है। जान का खतरा है। तुरंत कार्रवाई करें।"),
           (M, "{area} में {n} दिनों से बार-बार बिजली कटौती हो रही है।"),
           (L, "{area} की गली में स्ट्रीट लाइट नहीं जल रही है।")],
 "Sanitation": [(H, "{area} में सीवर का गंदा पानी सड़क पर बह रहा है। बीमारी फैलने का खतरा है।"),
           (M, "{area} में {n} दिनों से कचरा नहीं उठाया गया है।"),
           (L, "{area} के पास कूड़ेदान भरा हुआ है, कृपया खाली करवाएँ।")],
 "Health": [(H, "{area} के सरकारी अस्पताल में इमरजेंसी में डॉक्टर नहीं है। मरीज गंभीर हालत में हैं।"),
           (M, "{area} के स्वास्थ्य केंद्र में दवाइयाँ उपलब्ध नहीं हैं।"),
           (L, "{area} के स्वास्थ्य केंद्र के प्रतीक्षालय में बैठने की जगह नहीं है।")],
 "Police": [(H, "{area} में रात के समय महिलाओं से चेन स्नैचिंग हो रही है। तुरंत पुलिस गश्त की जरूरत है।"),
           (M, "{area} की गली में रात को शराब पीकर कुछ लोग झगड़ा करते हैं।"),
           (L, "{area} के पास गाड़ियाँ गलत जगह पार्क की जा रही हैं।")],
}
T["te"] = {
 "Water": [(H, "{area} ప్రాంతంలో {n} రోజులుగా తాగునీరు రావడం లేదు. పిల్లలు, వృద్ధులు చాలా ఇబ్బంది పడుతున్నారు. వెంటనే చర్య తీసుకోండి."),
           (M, "{area} వీధిలో నీటి పైపు పగిలి నీరు వృథా అవుతోంది."),
           (L, "{area} ప్రాంతంలో నీటి ఒత్తిడి తక్కువగా ఉంది, దయచేసి సరిచేయండి.")],
 "Roads": [(H, "{area} ప్రధాన రహదారిపై పెద్ద గుంత ఉంది. నిన్న ఒక బైక్ ప్రమాదానికి గురైంది. వెంటనే మరమ్మతు చేయండి."),
           (M, "{area} రోడ్డు {n} నెలలుగా పాడై ఉంది."),
           (L, "{area} వీధిలో రోడ్డు గతుకులుగా ఉంది, కొత్త రోడ్డు వేయాలి.")],
 "Electricity": [(H, "{area} లో విద్యుత్ తీగ తెగి రోడ్డుపై పడి ఉంది. ప్రాణాపాయం ఉంది. వెంటనే చర్య తీసుకోండి."),
           (M, "{area} ప్రాంతంలో {n} రోజులుగా తరచుగా కరెంటు కోతలు ఉన్నాయి."),
           (L, "{area} వీధిలో వీధి దీపం వెలగడం లేదు.")],
 "Sanitation": [(H, "{area} లో డ్రైనేజీ మురుగు నీరు రోడ్డుపై పొంగి ప్రవహిస్తోంది. వ్యాధులు వ్యాపించే ప్రమాదం ఉంది."),
           (M, "{area} లో {n} రోజులుగా చెత్త తీయడం లేదు."),
           (L, "{area} దగ్గర చెత్త డబ్బా నిండిపోయింది, దయచేసి ఖాళీ చేయించండి.")],
 "Health": [(H, "{area} ప్రభుత్వ ఆసుపత్రిలో అత్యవసర విభాగంలో డాక్టర్ లేరు. రోగులు ప్రమాదకర స్థితిలో ఉన్నారు."),
           (M, "{area} ప్రాథమిక ఆరోగ్య కేంద్రంలో మందులు అందుబాటులో లేవు."),
           (L, "{area} ఆరోగ్య కేంద్రంలో వెయిటింగ్ రూమ్‌లో కూర్చునే సదుపాయం లేదు.")],
 "Police": [(H, "{area} లో రాత్రివేళ మహిళల వద్ద గొలుసు దొంగతనాలు జరుగుతున్నాయి. వెంటనే పోలీసు గస్తీ కావాలి."),
           (M, "{area} వీధిలో రాత్రిళ్లు తాగి కొందరు గొడవ చేస్తున్నారు."),
           (L, "{area} దగ్గర వాహనాలు తప్పుగా పార్క్ చేస్తున్నారు.")],
}
# Tanglish = Tamil written in English letters mixed with English (very common in real petitions)
T["tl"] = {
 "Water": [(H, "{area} la {n} naala thanni varala, kids and old people romba kashtapaduraanga. Immediate ah action edunga."),
           (M, "{area} street la water pipe udanju thanni waste aaguthu.")],
 "Roads": [(H, "{area} main road la periya pallam irukku, yesterday oru bike accident aachu. Urgent ah fix pannunga."),
           (M, "{area} road romba mosama irukku, {n} month ah repair pannala.")],
 "Electricity": [(H, "{area} la current wire aruntu road la vizhundhuruku, uyirukku abathu. Please immediately check pannunga."),
           (M, "{area} la {n} days ah frequent ah power cut aaguthu.")],
 "Sanitation": [(H, "{area} la sewage road la overflow aaguthu, disease spread aagura risk irukku."),
           (M, "{area} street la {n} days ah garbage edukkala.")],
 "Health": [(H, "{area} government hospital la emergency ku doctor illa, patients serious condition la irukkanga."),
           (M, "{area} health centre la medicine illa, pls arrange pannunga.")],
 "Police": [(H, "{area} la night time la chain snatching nadakkuthu, police patrol immediately venum."),
           (M, "{area} street la night la konjam per kudichitu sandai podraanga.")],
}

PARA = {  # English re-wordings (same issue) -> positive duplicate pairs
 "Water": {0: "Our area {area} has been without drinking water for the past {n} days. Kids and senior citizens are in a bad state. Need urgent help.",
           2: "Pipe burst in {area}, a lot of water is going waste on the main street for {n} days."},
 "Roads": {0: "Yesterday a bike rider got hurt because of a very big pothole on the main road in {area}. Fix it as soon as possible.",
           2: "The road in {area} is in bad condition for {n} months, it should be relaid."},
 "Electricity": {0: "An electric wire is hanging down on the street in {area} after snapping. It can kill someone. Come immediately.",
           2: "Power keeps going off again and again in {area}, this has been happening for {n} days."},
 "Sanitation": {0: "Drain water is flowing over the road in {area}. People may fall ill. Please get it cleaned quickly.",
           2: "Nobody has collected the garbage in {area} for {n} days and the smell is terrible."},
 "Health": {0: "The emergency ward at the government hospital in {area} has no doctor on duty. Patients are in serious condition.",
           2: "The primary health centre in {area} has had no medicines in stock for {n} days."},
 "Police": {0: "Thieves are snatching chains from women at night in {area}. Women feel unsafe, we need police patrol urgently.",
           2: "Every night a few men get drunk and make trouble on a street in {area}."},
}

PRE = {"en": ["", "", "Sir, ", "Respected Sir/Madam, ", "Dear Officer, "],
       "ta": ["", "", "ஐயா, ", "அன்புடையீர், "], "hi": ["", "", "महोदय, ", "आदरणीय अधिकारी, "],
       "te": ["", "", "అయ్యా, ", "గౌరవనీయులైన అధికారి గారికి, "], "tl": ["", "", "Sir, ", "Hello sir, "]}
SUF = {"en": ["", "", " Kindly do the needful.", " Please look into this.", " Thank you."],
       "ta": ["", "", " நன்றி.", " தயவுசெய்து கவனிக்கவும்."], "hi": ["", "", " धन्यवाद।", " कृपया ध्यान दें।"],
       "te": ["", "", " ధన్యవాదాలు.", " దయచేసి పరిశీలించండి."], "tl": ["", "", " Thanks.", " Pls check pannunga."]}
PER_TEMPLATE = {"en": 4, "ta": 3, "hi": 3, "te": 2, "tl": 3}
HELD_OUT_EN = {1, 3}   # English template indices (per dept) kept out of training

def area_name(a, lang):
    return a["en"][0] if lang in ("en", "tl") else a[lang]

def render(tmpl, lang, area, rng):
    txt = tmpl.format(area=area_name(area, lang), n=rng.randint(3, 9))
    pre, suf = rng.choice(PRE[lang]), rng.choice(SUF[lang])
    if pre and lang in ("en", "tl") and txt[:1].isupper():
        txt = txt[0].lower() + txt[1:]
    return pre + txt + suf

HARD = [  # hand-written, messy, realistic (text, department, urgency, language)
 ("no water in our street since monday!! pls help, 3 small kids at home", "Water", H, "en"),
 ("tap leaking continuously near Guindy bus stop, wasting lot of water", "Water", M, "en"),
 ("big pothole near Porur signal, almost fell from my scooter, someone will die", "Roads", H, "en"),
 ("road near Velachery market is full of small potholes since last rains", "Roads", M, "en"),
 ("sparks coming from the pole near my house in Pallavaram, please come fast", "Electricity", H, "en"),
 ("our street lamp has been off for a week in Ambattur", "Electricity", L, "en"),
 ("drainage water mixing with road in Tambaram, children walking through it", "Sanitation", H, "en"),
 ("garbage truck skipped our lane again this week", "Sanitation", M, "en"),
 ("my father has breathing problem, PHC in Medavakkam says no oxygen, no doctor available", "Health", H, "en"),
 ("PHC token system is confusing, long queue every morning", "Health", L, "en"),
 ("drunk men fighting with knives outside Chromepet station area, shops closing", "Police", H, "en"),
 ("bike parked blocking our gate in Sholinganallur daily", "Police", L, "en"),
 ("எங்கள் தெருவில் மூன்று நாட்களாக தண்ணீர் இல்லை, குழந்தைகள் தவிக்கிறார்கள்", "Water", H, "ta"),
 ("சாலையில் குழி இருப்பதால் தினமும் வாகனங்கள் சிரமப்படுகின்றன", "Roads", M, "ta"),
 ("மின்மாற்றியில் இருந்து தீப்பொறி வருகிறது, உடனே வாருங்கள்", "Electricity", H, "ta"),
 ("தெருவில் குப்பை தொட்டி இல்லை, மக்கள் சாலையோரம் குப்பை போடுகிறார்கள்", "Sanitation", L, "ta"),
 ("டெங்கு காய்ச்சல் அதிகமாகிறது, மருத்துவ முகாம் நடத்துங்கள்", "Health", M, "ta"),
 ("இரவில் திருடர்கள் வீடுகளுக்குள் புகுந்து திருடுகிறார்கள், போலீஸ் ரோந்து வேண்டும்", "Police", H, "ta"),
 ("हमारे मोहल्ले में दो दिन से पानी नहीं आया, कृपया जल्दी समाधान करें", "Water", M, "hi"),
 ("सड़क पर खुला मैनहोल है, किसी की जान जा सकती है", "Roads", H, "hi"),
 ("घर के बाहर बिजली का खंभा झुका हुआ है, गिरने का डर है", "Electricity", H, "hi"),
 ("नाली जाम है और बदबू आ रही है", "Sanitation", M, "hi"),
 ("अस्पताल में डॉक्टर समय पर नहीं आते, मरीजों को इंतजार करना पड़ता है", "Health", M, "hi"),
 ("पास की दुकान पर रात में जुआ चलता है, पुलिस कार्रवाई करे", "Police", M, "hi"),
 ("మా వీధిలో నీళ్లు రావడం లేదు, దయచేసి చూడండి", "Water", M, "te"),
 ("రోడ్డుపై పెద్ద గుంత వల్ల రోజూ ప్రమాదాలు జరుగుతున్నాయి", "Roads", H, "te"),
 ("మా ఇంటి దగ్గర వీధి దీపాలు పని చేయడం లేదు", "Electricity", L, "te"),
 ("కాలువలో చెత్త నిండిపోయి దుర్వాసన వస్తోంది", "Sanitation", M, "te"),
 ("ఆసుపత్రిలో అంబులెన్స్ సేవ అందుబాటులో లేదు, అత్యవసరం", "Health", H, "te"),
 ("మా ప్రాంతంలో రాత్రిపూట దొంగతనాలు పెరిగాయి, పోలీసులు గస్తీ పెట్టాలి", "Police", H, "te"),
 ("street la thanni varala 4 days ah, please do something", "Water", H, "tl"),
 ("road la pallam romba irukku, vandi ottave mudiyala", "Roads", M, "tl"),
 ("current poidichu 2 days ah, transformer problem nu sollraanga", "Electricity", M, "tl"),
 ("kuppai thotti overflow aagi nikkuthu, konjam clean pannunga", "Sanitation", L, "tl"),
 ("hospital la nurse yaarum illa, patient ku saline poda kooda aal illa", "Health", H, "tl"),
 ("night la bike racing pandraanga, thookam varala, police varanum", "Police", M, "tl"),
]

def main():
    rng = random.Random(SEED)
    rows, pid = [], 0
    def add(text, lang, dept, urg, tid, area, grp="", role="", split="train"):
        nonlocal pid
        pid += 1
        rows.append(dict(id=f"P{pid:04d}", text=text, language=lang, department=dept, urgency=urg,
                         template_id=tid, area=area["key"] if area else "", dup_group=grp, dup_role=role, split=split))
        return rows[-1]["id"]

    seen = set()
    for lang, per in PER_TEMPLATE.items():
        for dept in DEPTS:
            for i, (urg, tmpl) in enumerate(T[lang][dept]):
                split = "test" if (lang == "en" and i in HELD_OUT_EN) else "train"
                made, tries = 0, 0
                while made < per and tries < 100:
                    tries += 1
                    area = rng.choice(AREAS)
                    txt = render(tmpl, lang, area, rng)
                    if txt in seen: continue
                    seen.add(txt); made += 1
                    add(txt, lang, dept, urg, f"{lang}-{dept}-{i}", area, split=split)

    # ---- duplicate groups (always TRAIN split; A = "already filed", B = the repeat) ----
    gno, pairs = 0, []
    for dept in DEPTS:                      # English paraphrase duplicates
        for i in (0, 2):
            for area in rng.sample(AREAS, 2):
                gno += 1; g = f"D{gno:03d}"
                urg, tmpl = T["en"][dept][i]
                a = add(render(tmpl, "en", area, rng), "en", dept, urg, f"en-{dept}-{i}", area, g, "A")
                b = add(PARA[dept][i].format(area=area["en"][0], n=rng.randint(3, 9)), "en", dept, urg, f"en-{dept}-{i}-para", area, g, "B")
                pairs.append((a, b, 1, g))
    for lang in ("ta", "hi", "te", "tl"):   # other languages: same issue re-filed by a neighbour
        for dept in DEPTS:
            area = rng.choice(AREAS)
            urg, tmpl = T[lang][dept][0]
            gno += 1; g = f"D{gno:03d}"
            ta, tb = render(tmpl, lang, area, rng), render(tmpl, lang, area, rng)
            while tb == ta: tb = render(tmpl, lang, area, rng)
            a = add(ta, lang, dept, urg, f"{lang}-{dept}-0", area, g, "A")
            b = add(tb, lang, dept, urg, f"{lang}-{dept}-0", area, g, "B")
            pairs.append((a, b, 1, g))

    by_id = {r["id"]: r for r in rows}
    A_ids = [p[0] for p in pairs]
    for _ in range(len(pairs) * 2):         # negatives: same dept diff area, or different dept
        a, b = rng.sample(A_ids + [p[1] for p in pairs], 2)
        ra, rb = by_id[a], by_id[b]
        if ra["dup_group"] == rb["dup_group"]: continue
        pairs.append((a, b, 0, ""))

    hard = [dict(id=f"H{i+1:03d}", text=t, language=l, department=d, urgency=u) for i, (t, d, u, l) in enumerate(HARD)]

    def dump(name, data, fields):
        with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(data)
    fields = list(rows[0].keys())
    dump("petitions.csv", rows, fields)
    dump("train.csv", [r for r in rows if r["split"] == "train"], fields)
    dump("test_heldout.csv", [r for r in rows if r["split"] == "test"], fields)
    dump("hard_test.csv", hard, ["id", "text", "language", "department", "urgency"])
    with open(os.path.join(HERE, "duplicate_pairs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["id_a", "id_b", "is_duplicate", "group"]); w.writerows(pairs)

    from collections import Counter
    print("total petitions:", len(rows), "| train:", sum(r["split"] == "train" for r in rows),
          "| held-out test:", sum(r["split"] == "test" for r in rows), "| hard test:", len(hard))
    print("by language:", dict(Counter(r["language"] for r in rows)))
    print("by department:", dict(Counter(r["department"] for r in rows)))
    print("by urgency:", dict(Counter(r["urgency"] for r in rows)))
    print("duplicate pairs: pos", sum(p[2] for p in pairs), "neg", sum(1 - p[2] for p in pairs))

if __name__ == "__main__":
    main()
