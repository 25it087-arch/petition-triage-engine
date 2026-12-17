# Petition Triage Engine for Citizen Grievances (HackNorth 1.3)

Reads a petition (English / Tamil / Hindi / Telugu / Tanglish) and returns **department, urgency + reason, one-line summary, and earlier duplicate petitions**. Clerk dashboard, hotspot map, voice input and petitioner status tracking included.

```
Petition -> clean + mask place names -> TF-IDF (char+word n-grams) -> Department clf (LogReg + keyword prior)
                                                                    -> Urgency (safety-cue rules + LogReg, with reason)
         -> duplicate check (text similarity + same dept + same area) -> clerk view (review + route)
```

## Run
```bash
pip install -r requirements.txt
python data/generate_dataset.py     # seeded synthetic data (no real citizen data)
python evaluate.py                  # metrics + reports/error_analysis.md
python backend/app.py               # open http://localhost:5000
```
Optional upgrade for cross-lingual duplicates: `pip install sentence-transformers` then `USE_EMBEDDINGS=1 python backend/app.py`
(uses paraphrase-multilingual-MiniLM-L12-v2; re-run `evaluate.py` with the same flag to re-tune the threshold).

## Layout
- `data/generate_dataset.py` -> `petitions.csv` (420), `train.csv`, `test_heldout.csv` (unseen templates), `hard_test.csv` (36 hand-written messy), `duplicate_pairs.csv`
- `backend/triage.py` (engine), `backend/app.py` (Flask + SQLite API), `backend/gazetteer.py` (areas), `backend/static/index.html` (UI)
- `evaluate.py` -> `reports/metrics.json`, `reports/error_analysis.md`

## API
`POST /api/analyze` · `POST /api/petitions` · `GET /api/petitions?department=&urgency=&status=` · `PATCH /api/petitions/<id>` · `GET /api/petitions/<id>` · `GET /api/stats` · `GET /api/metrics` · `GET /api/samples`

## Honest limitations
Synthetic template-based data is easier than real petitions; low-resource languages have few examples; urgency cue lexicon can miss new danger phrasing.
Next steps: IndicBERT fine-tune, IndicTrans2 normalisation, IndicVoices ASR, more LLM-paraphrased data.
