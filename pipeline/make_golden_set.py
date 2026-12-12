# python -m pipeline.make_golden_set   (after a fetch + build)
# Picks 20 freshly fetched posts that the LLM deep-labelled, mixed by returned Y/N/U, and writes
# outputs/golden_set_TO_LABEL.csv (you label by hand) + outputs/golden_set_AI_LABELS.csv (hidden answers).
import json
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
d = pd.read_csv(ROOT / "outputs/labelled_all.csv")
cache = json.load(open(ROOT / "data/processed/deep_labels.json"))
lab = pd.DataFrame([dict(v, id=k) for k, v in cache.items()])[["id", "ret", "reason", "alt"]]
m = d.merge(lab, on="id")
m = m[(m.ret != "X") & m.text.str.len().between(80, 600)]
if len(m) < 20:
    raise SystemExit(f"Only {len(m)} deep-labelled posts match the current data. Set an LLM key and run a fetch first.")
g = pd.concat([m[m.ret == r].sample(min(n, (m.ret == r).sum()), random_state=11) for r, n in [("Y", 6), ("N", 7), ("U", 7)]])
g = pd.concat([g, m[~m.id.isin(g.id)].sample(20 - len(g), random_state=1)]) if len(g) < 20 else g
g = g.sample(frac=1, random_state=4).reset_index(drop=True); g.insert(0, "gid", [f"G{i+1:02d}" for i in range(len(g))])
(ROOT / "outputs").mkdir(exist_ok=True)
h = g[["gid", "id", "source", "rating", "text"]].copy()
for c in ["human_returned (Y/N/U)", "human_reason", "human_alternative", "human_notes"]: h[c] = ""
h.to_csv(ROOT / "outputs/golden_set_TO_LABEL.csv", index=False)
g[["gid", "id", "ret", "reason", "alt", "repeat_signal", "alternative", "topics"]].rename(columns={"ret": "claude_returned", "reason": "claude_reason", "alt": "claude_alternative", "repeat_signal": "codebook_returned", "alternative": "codebook_alternative", "topics": "codebook_topics"}).to_csv(ROOT / "outputs/golden_set_AI_LABELS.csv", index=False)
print("Wrote outputs/golden_set_TO_LABEL.csv - label it without opening golden_set_AI_LABELS.csv")
