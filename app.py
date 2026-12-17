"""Flask API + static frontend.   Run:  python backend/app.py   ->  http://localhost:5000"""
import csv, json, os, random, sqlite3, datetime
from functools import wraps
from flask import Flask, jsonify, request, send_from_directory, session, redirect
from werkzeug.security import generate_password_hash, check_password_hash
from triage import TriageEngine, DATA, REPORTS, URG_RANK
from gazetteer import BY_KEY

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "petitions.db")
app = Flask(__name__, static_folder=os.path.join(HERE, "static"))
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")   # change in production
engine = TriageEngine()
STATUSES = ["New", "Routed", "In Progress", "Resolved", "Rejected"]

def conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS petitions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT, language TEXT, department TEXT, dept_conf REAL,
          urgency TEXT, urgency_reason TEXT, summary TEXT, summary_en TEXT, location TEXT,
          status TEXT DEFAULT 'New', dup_of INTEGER, dup_score REAL, created_at TEXT);
        CREATE TABLE IF NOT EXISTS users(
          username TEXT PRIMARY KEY, name TEXT, password_hash TEXT, role TEXT, phone TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, petition_id INTEGER, ts TEXT, message TEXT);""")
        cols = [r[1] for r in c.execute("PRAGMA table_info(petitions)")]
        if "submitted_by" not in cols:
            c.execute("ALTER TABLE petitions ADD COLUMN submitted_by TEXT")
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for u, n, p, role in [("clerk", "Clerk Officer", "clerk123", "clerk"), ("citizen", "Demo Citizen", "citizen123", "citizen")]:
                c.execute("INSERT INTO users VALUES(?,?,?,?,NULL)", (u, n, generate_password_hash(p), role))
        if c.execute("SELECT COUNT(*) FROM petitions").fetchone()[0] == 0:
            seed(c)

def now(): return datetime.datetime.now().isoformat(timespec="seconds")

def rows_from_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f: return list(csv.DictReader(f))

def seed(c):
    """Pre-load a sample set of 'already filed' petitions so duplicate search has something to match."""
    rows = rows_from_csv("petitions.csv"); rnd = random.Random(7)
    chosen = [r for r in rows if r["dup_role"] == "A"] + rnd.sample([r for r in rows if not r["dup_group"] and r["split"] == "train"], 60)
    rnd.shuffle(chosen)
    for r in chosen:
        a = engine.analyze(r["text"])
        c.execute("INSERT INTO petitions(text,language,department,dept_conf,urgency,urgency_reason,summary,summary_en,location,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (r["text"], a["language"], a["department"], a["department_confidence"], a["urgency"], a["urgency_reason"],
                   a["summary"], a["summary_en"], a["location"], "New", now()))
    c.commit()

def row_dict(r):
    return dict(r)

def candidates(c):
    return [dict(r) for r in c.execute("SELECT id,text,department,location FROM petitions")]

def save(text, user=None):
    with conn() as c:
        a = engine.analyze(text)
        dups = engine.find_duplicates(text, a["department"], a["location"], candidates(c))
        top = dups[0] if dups else None
        root = None
        if top:
            r = c.execute("SELECT dup_of FROM petitions WHERE id=?", (top["id"],)).fetchone()
            root = r["dup_of"] or top["id"]
        cur = c.execute("INSERT INTO petitions(text,language,department,dept_conf,urgency,urgency_reason,summary,summary_en,location,status,dup_of,dup_score,created_at,submitted_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (text, a["language"], a["department"], a["department_confidence"], a["urgency"], a["urgency_reason"],
                         a["summary"], a["summary_en"], a["location"], "New", root, top["score"] if top else None, now(), user))
        pid = cur.lastrowid
        c.execute("INSERT INTO events(petition_id,ts,message) VALUES(?,?,?)", (pid, now(), "Petition received and auto-triaged"))
        if root: c.execute("INSERT INTO events(petition_id,ts,message) VALUES(?,?,?)", (pid, now(), f"Linked to earlier petition #{root} as a repeat complaint"))
        c.commit()
        return pid, a, dups


# ------------------------------------------------------------------ auth
def current_user():
    return {"username": session["u"], "name": session["n"], "role": session["r"]} if "u" in session else None

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not current_user(): return jsonify(error="Please log in"), 401
        return f(*a, **k)
    return w

def clerk_required(f):
    @wraps(f)
    def w(*a, **k):
        u = current_user()
        if not u: return jsonify(error="Please log in"), 401
        if u["role"] != "clerk": return jsonify(error="Clerk access only"), 403
        return f(*a, **k)
    return w

def start_session(row):
    session.clear(); session["u"], session["n"], session["r"] = row["username"], row["name"], row["role"]

@app.get("/login")
def login_page(): return send_from_directory(app.static_folder, "login.html")

@app.post("/api/login")
def login():
    b = request.get_json(force=True)
    with conn() as c:
        r = c.execute("SELECT * FROM users WHERE username=?", ((b.get("username") or "").strip().lower(),)).fetchone()
    if not r or not check_password_hash(r["password_hash"], b.get("password") or ""):
        return jsonify(error="Wrong username or password"), 401
    start_session(r); return jsonify(current_user())

@app.post("/api/register")      # citizens only; clerk accounts are created by admin
def register():
    b = request.get_json(force=True)
    u, n, p = (b.get("username") or "").strip().lower(), (b.get("name") or "").strip(), b.get("password") or ""
    if len(u) < 3 or not u.replace("_", "").isalnum(): return jsonify(error="Username: 3+ letters/numbers"), 400
    if len(p) < 6: return jsonify(error="Password must be at least 6 characters"), 400
    with conn() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (u,)).fetchone(): return jsonify(error="Username already taken"), 409
        c.execute("INSERT INTO users VALUES(?,?,?,?,?)", (u, n or u, generate_password_hash(p), "citizen", (b.get("phone") or "").strip()))
        c.commit(); r = c.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    start_session(r); return jsonify(current_user()), 201

@app.post("/api/logout")
def logout(): session.clear(); return jsonify(ok=True)

@app.get("/api/me")
def me():
    u = current_user()
    return (jsonify(u), 200) if u else (jsonify(error="Not logged in"), 401)

@app.get("/api/my-petitions")
@login_required
def my_petitions():
    with conn() as c:
        rows = [dict(r) for r in c.execute("SELECT id,summary,department,urgency,status,created_at FROM petitions WHERE submitted_by=? ORDER BY id DESC", (session["u"],))]
    return jsonify(rows)

@app.get("/")
def index():
    if not current_user(): return redirect("/login")
    return send_from_directory(app.static_folder, "index.html")

@app.post("/api/analyze")           # preview only, nothing saved
@login_required
def analyze():
    text = (request.get_json(force=True).get("text") or "").strip()
    if len(text) < 5: return jsonify(error="Please enter a petition (at least a few words)."), 400
    with conn() as c:
        a = engine.analyze(text)
        a["duplicates"] = engine.find_duplicates(text, a["department"], a["location"], candidates(c))
    return jsonify(a)

@app.post("/api/petitions")         # analyze + save
@login_required
def create():
    text = (request.get_json(force=True).get("text") or "").strip()
    if len(text) < 5: return jsonify(error="Please enter a petition (at least a few words)."), 400
    pid, a, dups = save(text, session["u"]); a["duplicates"] = dups; a["id"] = pid
    return jsonify(a), 201

@app.get("/api/petitions")
@clerk_required
def list_petitions():
    q, args = "SELECT * FROM petitions WHERE 1=1", []
    for f in ("department", "urgency", "status", "language"):
        if request.args.get(f): q += f" AND {f}=?"; args.append(request.args[f])
    if request.args.get("hide_duplicates") == "1": q += " AND dup_of IS NULL"
    with conn() as c:
        rows = [row_dict(r) for r in c.execute(q, args)]
        counts = dict(c.execute("SELECT dup_of, COUNT(*) FROM petitions WHERE dup_of IS NOT NULL GROUP BY dup_of").fetchall())
    for r in rows: r["repeat_count"] = counts.get(r["id"], 0)
    rows.sort(key=lambda r: (URG_RANK[r["urgency"]], -r["repeat_count"], r["created_at"]), reverse=False)
    return jsonify(rows[:300])

@app.get("/api/petitions/<int:pid>")
@login_required
def get_petition(pid):
    with conn() as c:
        r = c.execute("SELECT * FROM petitions WHERE id=?", (pid,)).fetchone()
        if not r or (session["r"] != "clerk" and r["submitted_by"] != session["u"]): return jsonify(error="Petition not found"), 404
        ev = [dict(e) for e in c.execute("SELECT ts,message FROM events WHERE petition_id=? ORDER BY id", (pid,))]
    return jsonify(dict(r, events=ev))

@app.patch("/api/petitions/<int:pid>")   # clerk: route / change status / override department
@clerk_required
def update(pid):
    body = request.get_json(force=True)
    with conn() as c:
        r = c.execute("SELECT * FROM petitions WHERE id=?", (pid,)).fetchone()
        if not r: return jsonify(error="Petition not found"), 404
        if body.get("department") and body["department"] in engine.departments and body["department"] != r["department"]:
            c.execute("UPDATE petitions SET department=? WHERE id=?", (body["department"], pid))
            c.execute("INSERT INTO events(petition_id,ts,message) VALUES(?,?,?)", (pid, now(), f"Clerk re-routed to {body['department']} department"))
        if body.get("status") in STATUSES and body["status"] != r["status"]:
            c.execute("UPDATE petitions SET status=? WHERE id=?", (body["status"], pid))
            c.execute("INSERT INTO events(petition_id,ts,message) VALUES(?,?,?)", (pid, now(), f"Status updated to {body['status']} (SMS/email sent to petitioner)"))
        c.commit()
    return get_petition(pid)

@app.get("/api/stats")
@clerk_required
def stats():
    with conn() as c:
        g = lambda col: {r[0] or "Unknown": r[1] for r in c.execute(f"SELECT {col}, COUNT(*) FROM petitions GROUP BY {col}")}
        hot = []
        for r in c.execute("SELECT location, COUNT(*) n, SUM(urgency='High') hi FROM petitions WHERE location IS NOT NULL GROUP BY location ORDER BY n DESC"):
            a = BY_KEY[r["location"]]; hot.append({"area": r["location"], "count": r["n"], "high": r["hi"], "lat": a["lat"], "lon": a["lon"]})
        total = c.execute("SELECT COUNT(*) FROM petitions").fetchone()[0]
        dups = c.execute("SELECT COUNT(*) FROM petitions WHERE dup_of IS NOT NULL").fetchone()[0]
        top = [dict(r) for r in c.execute("""SELECT p.id, p.summary, p.department, p.location, COUNT(d.id) repeats FROM petitions p
                  JOIN petitions d ON d.dup_of=p.id GROUP BY p.id ORDER BY repeats DESC LIMIT 5""")]
    return jsonify(total=total, duplicates=dups, by_department=g("department"), by_urgency=g("urgency"),
                   by_language=g("language"), by_status=g("status"), hotspots=hot, top_repeats=top)

@app.get("/api/metrics")
@clerk_required
def metrics():
    p = os.path.join(REPORTS, "metrics.json")
    return jsonify(json.load(open(p, encoding="utf-8"))) if os.path.exists(p) else (jsonify(error="Run evaluate.py first"), 404)

@app.get("/api/samples")
@login_required
def samples():
    """Demo texts. 'repeat' ones are re-worded copies of petitions pre-loaded in the DB -> duplicate demo."""
    rows = rows_from_csv("petitions.csv"); hard = rows_from_csv("hard_test.csv")
    out = []
    for lang in ("en", "ta", "hi", "te", "tl"):
        b = [r for r in rows if r["dup_role"] == "B" and r["language"] == lang and r["urgency"] == "High"]
        if b: out.append({"label": f"Repeat complaint ({lang})", "text": b[0]["text"], "kind": "repeat"})
        h = [r for r in hard if r["language"] == lang]
        if h: out.append({"label": f"Messy new ({lang})", "text": h[0]["text"], "kind": "new"})
    return jsonify(out)

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
