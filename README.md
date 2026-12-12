# UC Repeat-Booking Discovery Engine

An AI discovery engine that **fetches public conversations about Urban Company live, when you click**. It labels each post against the 90-day repeat chain, finds themes, deep-reads a sample with an LLM, corrects for review bias, and ranks the opportunity areas that can be fixed from the customer's side. A RAG "Ask the engine" box answers questions with cited posts.

Same shape as the Mutual-fund-RAG repo: **FastAPI** + vanilla **HTML/JS**, `ingestion/` → `pipeline/` → `ui/`, with Render or Docker deploy.

---

## How data flows

```
[Fetch latest data] button  ──►  POST /api/refresh  (background job, progress at /api/status)
        │
        ▼
ingestion/run_ingestion.py
  ├─ google_play.py          Play Store reviews (google-play-scraper, no key)
  ├─ app_store.py            App Store reviews (Apple public RSS, 500 max)
  ├─ youtube.py              comments on home-service videos (API key optional)
  ├─ reddit.py               city subreddits: UC threads + "which plumber do you use" threads
  ├─ trustpilot.py           public review pages (__NEXT_DATA__ JSON)
  ├─ consumer_complaints.py  ConsumerComplaints.in complaint pages
  └─ uc_filings.py           shareholder letters / call transcripts (PDF) → company facts
        │   clean: <5 words dropped, duplicates removed, funnel logged
        ▼
pipeline/build.py
  ├─ codebook.py      Hinglish-aware rules: category, topic, repeat signal, alternative, trigger
  ├─ TF-IDF + NMF     themes found with no codebook; each is auto-named, then reviewed by a human
  ├─ deep_label.py    LLM reads a stratified sample (cached by post id)
  ├─ bias weights     app stores ×0.5, complaint sites ×0.3, Reddit/YouTube ×1.0
  ├─ validation       codebook vs LLM agreement, golden set
  └─ scores           weighted share × customer-side fixability × link to leaving × happy share
        ▼
ui/static/data.json  ──►  dashboard, Ask the engine (RAG), Label a post, Explore
```

A source that fails on a run (rate limit, layout change, blocked IP) is logged in the dashboard. Its last good data is kept, so one blocked site does not wipe the corpus.

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env                    # optional: GROQ key for LLM features
python3 run.py                          # http://localhost:8000 → click "Fetch latest data"
```

Or from the command line:
```bash
python -m ingestion.run_ingestion                   # click-size (a few minutes)
python -m ingestion.run_ingestion --size full       # deep run: 20k Play reviews, 40 videos …
python -m ingestion.run_ingestion --sources reddit trustpilot
python -m pipeline.build                            # re-analyse without re-fetching
```

All queries, subreddits, limits and filing URLs are in `config/settings.py`.

## Deploy on Render
1. Push to GitHub. On Render, go to New → Web Service → Python.
2. Build: `pip install -r requirements.txt`. Start: `uvicorn ui.server:app --host 0.0.0.0 --port $PORT`.
3. Env: `GENERATOR_MODE=groq`, `GROQ_API_KEY`, and `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` (Reddit blocks most cloud IPs without OAuth). Optionally `YOUTUBE_API_KEY` and `ADMIN_TOKEN`.
4. Render's free disk is wiped on restart. Run one **full** fetch on your laptop, then commit `data/raw/*.csv`, `data/processed/*` and `ui/static/data.json`, so the site opens with data. The button then refreshes it.

## Golden set (for the AI Evidence Log)
```bash
python -m pipeline.make_golden_set     # 20 fresh posts → outputs/golden_set_TO_LABEL.csv
# label the human_* columns by hand, without opening golden_set_AI_LABELS.csv
python -m pipeline.score_golden_set    # agreement % and the disagreements
```

## Tests (offline)
`python -m pytest tests -q` uses `tests/fake_network.py`, which stands in for every site with real response shapes. Start the server with `UC_FAKE_NETWORK=1` to demo the Fetch button with no internet.

## Limits
- Public text gives **reasons**, not **rates**. It cannot measure Repeat90 itself.
- People who quietly never come back leave no posts. Generic Reddit "who do you call" threads are a proxy, and interviews fill the rest.
- Scrapers depend on each site's current layout. Trustpilot and ConsumerComplaints parsers may need a selector update if those sites change.
- Without an LLM key, deep labels come only from the cache: 175 posts that Claude labelled by hand.
