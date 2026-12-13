# pipeline/deep_label.py
# LLM "deep read" of a stratified sample: returned?, reason, alternative, unmet need.
# Results are cached by post id in data/processed/deep_labels.json, so a refresh only pays for new posts.
# The cache ships seeded with 175 labels Claude wrote by hand-reading posts (source="claude_manual").
import concurrent.futures, json, threading
from pathlib import Path
import pandas as pd
from pipeline import llm

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/processed/deep_labels.json"
REASONS = ["reliability", "no_slots", "skill_quality", "price", "post_service_fix", "support", "app_ux", "trust_behaviour",
           "wants_same_pro", "not_in_area", "next_need_not_noticed", "positive_quality", "other"]
ALTS = ["local", "other_app", "society_or_whatsapp", "service_centre", "diy", "own_help", "none"]

PROMPT = """You label posts about home services in India for a study of why Urban Company customers do or do not book again within 90 days.
Use ONLY what each text says. Never guess.
For each post return an object with:
 id, ret ("Y" says they return / are loyal, "N" says they will not return, "U" unclear, "X" not a customer voice or off-topic),
 reason (one of %s), alt (one of %s), happy_blocked (1 if they liked the service but something stopped the next booking, else 0),
 unmet (a short phrase naming a need nobody serves, or "").
Return JSON: {"labels": [ ... ]}
POSTS:
%s"""


def load():
    return json.load(open(CACHE)) if CACHE.exists() else {}


def pick(d, n):
    """Stratified sample: repeat statements, alternatives, triggers, positives, other sources."""
    d = d[d.on_topic & d.words.between(8, 120)]
    parts = [
        d[d.repeat_signal == "Returns / loyal"], d[d.repeat_signal == "Will not return"], d[d.repeat_signal == "Was loyal, now leaving"],
        d[d.alternative.str.len() > 0], d[d.sentiment == "positive"], d[~d.source.isin(["google_play"])],
    ]
    share = max(1, n // len(parts)); out = []
    for p in parts:
        out.append(p.sample(min(share, len(p)), random_state=7))
    return pd.concat(out).drop_duplicates("id").head(n)


def run(d, n=150, log=print):
    cache = load()
    if not llm.ready():
        log("Deep labels: no LLM key, using cached labels only"); return cache
    todo = pick(d, n); todo = todo[~todo.id.isin(cache.keys())]
    log(f"Deep labels: {len(todo)} new posts to read")
    rows = todo[["id", "text"]].to_dict("records")
    batches = [rows[i:i + 12] for i in range(0, len(rows), 12)]
    lock = threading.Lock()
    done = [0]

    def _run_batch(batch):
        txt = "\n".join(f'[{r["id"]}] {r["text"][:700]}' for r in batch)
        valid_ids = {r["id"] for r in batch}
        try:
            res = llm.complete(PROMPT % (REASONS, ALTS, txt), want_json=True, max_tokens=1500)
            with lock:
                for lab in res.get("labels", []):
                    if lab.get("id") in valid_ids:
                        lab["by"] = llm.mode(); cache[lab["id"]] = lab
        except Exception as e:
            with lock:
                log(f"Deep labels: batch failed ({str(e)[:80]})")
        with lock:
            done[0] += len(batch)
            log(f"Deep labels: {done[0]}/{len(rows)}")

    if batches:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(_run_batch, batches))
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    json.dump(cache, open(CACHE, "w"), indent=0)
    return cache
