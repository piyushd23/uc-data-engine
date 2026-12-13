# pipeline/build.py
# data/raw/all_raw.csv (fetched live) -> labels -> themes -> deep labels -> validation -> scores -> ui/static/data.json
#   python -m pipeline.build
import json, re, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from pipeline import codebook as cb, deep_label

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, OUT = ROOT / "data/raw", ROOT / "data/processed", ROOT / "ui/static/data.json"

# complaint-heavy sources count less; places where people talk freely count more
WEIGHTS = {"google_play": 0.5, "app_store": 0.5, "trustpilot": 0.3, "consumer_complaints": 0.3, "youtube": 1.0, "reddit": 1.0}
POS = r"good|great|excellent|best|nice|awesome|happy|satisf|amazing|love|thank|perfect|recommend|wonderful|superb|helpful|accha|badhiya|mast"
NEG = r"worst|bad|poor|pathetic|horrible|terrible|fraud|scam|cheat|useless|disappoint|never|waste|rude|not happy|unprofessional|bekar|ghatiya|loot"
POS_RX, NEG_RX = re.compile(POS), re.compile(NEG)
LEAVE = ["Will not return", "Was loyal, now leaving"]
FOCUS = ["Can't rebook same professional", "Next need / reminder", "Not available in my area", "Slot / availability", "Cancellation / no-show"]

_COMPILED = {}


def _compiled(rules):
    key = id(rules)
    if key not in _COMPILED:
        _COMPILED[key] = [(k, re.compile(p)) for k, p in rules.items()]
    return _COMPILED[key]


def tags(t, rules): return [k for k, rx in _compiled(rules) if rx.search(t)]


def label(d):
    d = d.copy()
    d["text"] = d["text"].astype(str).str.strip(); d["low"] = d.text.str.lower(); d["words"] = d.low.str.split().str.len()
    d["rating"] = pd.to_numeric(d.rating, errors="coerce")
    has_r = d["rating"].notna()
    pc = d["low"].str.count(POS_RX)
    nc = d["low"].str.count(NEG_RX)
    d["sentiment"] = np.select(
        [has_r & (d["rating"] >= 4), has_r & (d["rating"] <= 2), has_r, pc > nc, nc > pc, pc > 0],
        ["positive", "negative", "mixed", "positive", "negative", "mixed"],
        default="neutral",
    )
    d["category"] = d.low.apply(lambda t: tags(t, cb.CATEGORY))
    d["topics"] = d.low.apply(lambda t: tags(t, cb.TOPIC))
    d["topics"] = d.apply(lambda r: [t for t in r.topics if "(praise)" not in t or r.sentiment == "positive"], axis=1)
    d["alternative"] = d.low.apply(lambda t: tags(t, cb.ALTERNATIVE))
    d["need_trigger"] = d.low.apply(lambda t: tags(t, cb.NEED_TRIGGER))
    ry, rn = d.low.str.contains(cb.REPEAT_YES, regex=True), d.low.str.contains(cb.REPEAT_NO, regex=True)
    d["repeat_signal"] = np.select([rn & ~ry, ry & ~rn, ry & rn], ["Will not return", "Returns / loyal", "Was loyal, now leaving"], "Unknown")
    # Redos, warranty claims, and bookings ending in a refund do not count as repeat bookings
    no_count = d.low.str.contains(r"\b(?:redo|re-do|warrant\w*|guarantee|revisit|refund\w*)\b", regex=True)
    d.loc[no_count & (d.repeat_signal.eq("Returns / loyal") | d.low.str.contains(r"book(?:ed)? again|re-?book", regex=True)), "repeat_signal"] = "Does not count"
    # Negative (1-2 star) complaints should not be marked "Returns / loyal" unless they explicitly say they will book/use again
    neg_false_loyal = d.sentiment.eq("negative") & d.repeat_signal.eq("Returns / loyal") & ~d.low.str.contains(r"will (?:book|use) again", regex=True)
    d.loc[neg_false_loyal, "repeat_signal"] = "Unknown"
    d["expects_after"] = d.low.str.contains(cb.EXPECTATION_AFTER, regex=True)
    d["voice"] = "customer"
    # Quick-service housekeeping (InstaHelp) is excluded
    d.loc[d.category.apply(lambda cs: "InstaHelp" in cs), "voice"] = "excluded"
    d.loc[d.source.eq("youtube") & d.sub_source.astype(str).str.contains(r"IPO|Billion Dollar|work with|Joining|Career|share price|stock", case=False, regex=True), "voice"] = "non-customer"
    d.loc[d.low.str.contains(r"we're sorry|we understand your concern|team urbancompany|resolve@urbancompany|help@urbancompany"), "voice"] = "company reply"
    # generic Reddit threads that never touch home services are noise
    d.loc[d.source.eq("reddit") & ~d.is_uc_mention.astype(bool) & (d.category.str.len() == 0), "voice"] = "off-topic"
    d["on_topic"] = (d.voice == "customer") & ((d.topics.str.len() > 0) | (d.repeat_signal != "Unknown") | (d.alternative.str.len() > 0) | (d.need_trigger.str.len() > 0) | d.expects_after)
    d["repeat_relevant"] = d.on_topic & ((d.repeat_signal != "Unknown") | (d.alternative.str.len() > 0) | d.expects_after
        | d.topics.apply(lambda ts: any(t in ts for t in FOCUS)) | d.need_trigger.apply(lambda ts: any(t != "Breakdown / urgent" for t in ts)))
    d["weight"] = d.source.map(WEIGHTS).fillna(1.0)
    return d


def name_cluster(terms):
    t = " ".join(terms[:3])
    rules = [("charges|price|high", "Price & fees (out of scope)", "keep-out-of-scope"), ("cancel", "Last-minute cancellation / reschedule", "keep"),
             ("insta", "InstaHelp: no slots, packs unusable", "keep"), ("support|care", "Can't reach a human after a problem", "keep"),
             ("warranty|purifier|technician|repair", "Repair didn't hold / warranty", "keep"), ("cleaning|bathroom", "Cleaning quality", "keep"),
             ("excellent|polite|professional", "Professional, polite, skilled (praise)", "keep"), ("good service|good job|good", "Short praise, no detail", "drop: no content"),
             ("worst", "Generic venting ('worst')", "drop: no content"), ("time", "Waited, pro did not come", "keep: merged with cancellation"),
             ("waste|money", "Generic venting ('waste of money')", "drop: no content"), ("hai|nahi|bhi", "Hinglish stop-words (language artefact)", "drop: artefact"),
             ("slot|available", "No slots / service unavailable", "keep"), ("plumber|electrician|local", "Choosing a plumber / electrician", "keep"),
             ("app", "App generic", "drop: too broad"), ("urban", "Brand-name cluster", "drop: brand words")]
    for pat, nm, act in rules:
        if re.search(pat, t): return nm, act
    return "New theme: " + ", ".join(terms[:3]), "review by hand"


def themes(d):
    rel = d[d.on_topic]
    if len(rel) < 200: return []
    vec = TfidfVectorizer(max_df=0.4, min_df=5, max_features=5000, ngram_range=(1, 2), stop_words="english", token_pattern=r"(?u)\b[a-z][a-z]{2,}\b")
    X = vec.fit_transform(rel.low); K = min(14, max(4, len(rel) // 300))
    nmf = NMF(n_components=K, random_state=7, init="nndsvda", max_iter=200); W = nmf.fit_transform(X)
    terms = np.array(vec.get_feature_names_out()); lab = W.argmax(1); out = []
    for k in range(K):
        top = terms[np.argsort(nmf.components_[k])[::-1][:10]].tolist(); m = rel[lab == k]
        nm, act = name_cluster(top)
        out.append(dict(id=k, terms=top, n=int(len(m)), neg=round(float((m.sentiment == "negative").mean()), 2), name=nm, action=act))
    return out


def validate(d, cache):
    rows = [dict(v, id=k) for k, v in cache.items()]
    if not rows: return {"n_sample": 0}
    s = pd.DataFrame(rows).merge(d[["id", "text", "repeat_signal", "alternative", "topics"]], on="id", how="inner", suffixes=("_c", ""))
    if s.empty: return {"n_sample": 0}
    s2 = s[s.ret != "X"]
    rr = s2.repeat_signal.map({"Will not return": "N", "Returns / loyal": "Y", "Was loyal, now leaving": "N"}).fillna("U")
    alt_rule = s2.alternative.apply(lambda a: "yes" if a else "no"); alt_c = s2.alt.apply(lambda a: "no" if a in ("none", "", None) else "yes")
    RM = {"reliability": "Cancellation / no-show", "no_slots": "Slot / availability", "skill_quality": "Pro skill / quality", "price": "Price / extra charges",
          "post_service_fix": "Repeat problem / warranty", "support": "Support / refund", "app_ux": "App / booking UX", "trust_behaviour": "Trust / safety / behaviour",
          "wants_same_pro": "Can't rebook same professional", "not_in_area": "Not available in my area", "next_need_not_noticed": "Next need / reminder"}
    hit = s2[s2.reason.map(RM).notna()]
    miss = s2[rr != s2.ret].head(8)
    return dict(n_sample=int(len(s)), n_irrelevant=int((s.ret == "X").sum()), by=s.by.value_counts().to_dict() if "by" in s else {},
        returned_agreement=round(float((rr == s2.ret).mean()), 3), alternative_agreement=round(float((alt_rule == alt_c).mean()), 3),
        reason_in_topics=round(float(hit.apply(lambda r: RM[r.reason] in r.topics, axis=1).mean()), 3) if len(hit) else 0,
        confusion_returned=pd.crosstab(s2.ret, rr).to_dict(), claude_reason_counts=s2.reason.value_counts().to_dict(),
        claude_ret_counts=s2.ret.value_counts().to_dict(), claude_alt_counts=s2.alt.value_counts().to_dict(),
        happy_blocked=int(pd.to_numeric(s2.happy_blocked, errors="coerce").fillna(0).sum()), unmet=[u for u in s2.unmet.fillna("") if u],
        example_misses=[dict(text=r.text[:220], claude=r.ret, rule=rr[i]) for i, r in miss.iterrows()])


def run(log=print, deep_n=150):
    raw = pd.read_csv(RAW / "all_raw.csv")
    meta = json.load(open(RAW / "collection_log.json")) if (RAW / "collection_log.json").exists() else {}
    log(f"Labelling {len(raw)} posts …")
    d = label(raw); cust = d[d.on_topic]
    log("Finding themes (NMF) …"); clusters = themes(d)
    cache = deep_label.run(d, n=deep_n, log=log); val = validate(d, cache)

    base_no = float(cust.repeat_signal.isin(LEAVE).mean()) or 1e-9
    opps = []
    for t, ctrl in cb.CONTROLLABLE.items():
        m = cust[cust.topics.apply(lambda ts: t in ts)]
        if not len(m): continue
        opps.append(dict(topic=t, n=int(len(m)), weighted_share=round(float(m.weight.sum() / cust.weight.sum()), 4),
            churn_lift=round(float(m.repeat_signal.isin(LEAVE).mean()) / base_no, 2), happy_share=round(float(m.sentiment.isin(["positive", "mixed"]).mean()), 3),
            alt_share=round(float((m.alternative.str.len() > 0).mean()), 3), controllable=ctrl, step=cb.FUNNEL_MAP.get(t, ""), out_of_scope=t in cb.OUT_OF_SCOPE))
    if opps:
        mx = max(o["weighted_share"] for o in opps) or 1; ml = max(o["churn_lift"] for o in opps) or 1
        for o in opps:
            o["score"] = round(100 * (o["weighted_share"] / mx) * o["controllable"] * (0.5 + 0.5 * min(o["churn_lift"] / ml, 1)) * (0.6 + o["happy_share"]), 1)
        opps.sort(key=lambda o: -o["score"])

    def share(df): return {t: (round(float(df.topics.apply(lambda ts: t in ts).mean()), 3) if len(df) else 0) for t in cb.TOPIC}
    R, L = cust[cust.repeat_signal == "Returns / loyal"], cust[cust.repeat_signal.isin(LEAVE)]
    compare = dict(n_return=int(len(R)), n_leave=int(len(L)), returners=share(R), leavers=share(L),
                   ret_alt=round(float((R.alternative.str.len() > 0).mean()), 3) if len(R) else 0, leave_alt=round(float((L.alternative.str.len() > 0).mean()), 3) if len(L) else 0)
    cats = [c for c in cb.CATEGORY if c != "InstaHelp"]; cat_topic, alt_by_cat, trig_by_cat = {}, {}, {}
    def count(series):
        c = {}
        for a in series:
            for x in a: c[x] = c.get(x, 0) + 1
        return c
    for c in cats:
        m = cust[cust.category.apply(lambda cs: c in cs)]
        cat_topic[c] = {"_n": int(len(m)), "_neg": round(float((m.sentiment == "negative").mean()), 3) if len(m) else 0,
                        "_loyal": int((m.repeat_signal == "Returns / loyal").sum()), "_leave": int(m.repeat_signal.isin(LEAVE).sum()), **share(m)}
        alt_by_cat[c] = count(m.alternative); trig_by_cat[c] = count(m.need_trigger)

    low = cust.text.str.lower(); segments = {}
    for g, rules in cb.SEGMENTS.items():
        segments[g] = []
        for k, p in rules.items():
            m = cust[low.str.contains(p, regex=True)]
            segments[g].append(dict(name=k, n=int(len(m)), neg=round(float((m.sentiment == "negative").mean()), 3) if len(m) else 0,
                                    loyal=int((m.repeat_signal == "Returns / loyal").sum()), leave=int(m.repeat_signal.isin(LEAVE).sum())))
    exp = cust[cust.expects_after].text.str.lower()
    expect = {k: int(exp.str.contains(p).sum()) for k, p in cb.EXPECT.items()}

    src = d.groupby("source").agg(n=("id", "size"), on_topic=("on_topic", "sum"), pos=("sentiment", lambda s: round(float((s == "positive").mean()), 3)),
                                  neg=("sentiment", lambda s: round(float((s == "negative").mean()), 3)), weight=("weight", "first")).reset_index().to_dict("records")
    facts_f = PROC / "public_facts.json"
    facts = json.load(open(facts_f)) if facts_f.exists() and json.load(open(facts_f)) else json.load(open(PROC / "seed_facts.json"))

    keep = cust.sort_values("date", ascending=False)
    posts = [dict(id=r.id, s=r.source, d=str(r.date)[:10], r=None if pd.isna(r.rating) else int(r.rating), t=r.text[:420], c=r.category, tp=r.topics,
                  a=r.alternative, n=r.need_trigger, rs=r.repeat_signal, se=r.sentiment, u=r.url if isinstance(r.url, str) and r.url.startswith("https://") else "")
             for r in keep.itertuples()]
    fun = meta.get("funnel", [])
    out = dict(collected_at=meta.get("collected_at", ""), per_source_raw=meta.get("per_source_raw", {}), fetch_errors=meta.get("errors", {}),
        funnel=dict(steps=fun, total=int(len(d)), non_customer=int((d.voice != "customer").sum()), on_topic=int(d.on_topic.sum()),
                    repeat_relevant=int(d.repeat_relevant.sum()), in_app=len(posts)),
        n_sources=int(d.source.nunique()), sources=src, raw_clusters=clusters, validation=val, opportunities=opps, compare=compare, cat_topic=cat_topic,
        repeat_counts=cust.repeat_signal.value_counts().to_dict(), alt_counts=count(cust.alternative), trig_counts=count(cust.need_trigger),
        segments=segments, expect=expect, n_expects_after=int(cust.expects_after.sum()), alt_by_cat=alt_by_cat, trig_by_cat=trig_by_cat,
        public_facts=facts, posts=posts,
        codebook=dict(CATEGORY=cb.CATEGORY, TOPIC=cb.TOPIC, ALTERNATIVE=cb.ALTERNATIVE, NEED_TRIGGER=cb.NEED_TRIGGER, REPEAT_YES=cb.REPEAT_YES,
                      REPEAT_NO=cb.REPEAT_NO, FUNNEL_MAP=cb.FUNNEL_MAP, CONTROLLABLE=cb.CONTROLLABLE))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp"); json.dump(out, open(tmp, "w"), ensure_ascii=False, separators=(",", ":")); tmp.replace(OUT)
    (ROOT / "outputs").mkdir(exist_ok=True); d.drop(columns=["low"]).to_csv(ROOT / "outputs/labelled_all.csv", index=False)
    log(f"Built dashboard data: {len(d)} posts, {int(d.on_topic.sum())} on-topic, {len(posts)} in app")
    return out


if __name__ == "__main__":
    run()
