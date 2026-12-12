"""After you fill golden_set_TO_LABEL.csv by hand, run: python -m pipeline.score_golden_set"""
import pandas as pd
h = pd.read_csv("outputs/golden_set_TO_LABEL.csv"); a = pd.read_csv("outputs/golden_set_AI_LABELS.csv")
m = h.merge(a, on="gid")
rmap = {"Will not return": "N", "Returns / loyal": "Y", "Was loyal, now leaving": "N"}
m["codebook_ret"] = m.codebook_returned.map(rmap).fillna("U")
hr = m["human_returned (Y/N/U)"].astype(str).str.strip().str.upper()
print("Returned  - Claude agrees with you:", round((hr == m.claude_returned).mean() * 100), "%")
print("Returned  - Codebook agrees with you:", round((hr == m.codebook_ret).mean() * 100), "%")
print("Reason    - Claude agrees with you:", round((m.human_reason.astype(str).str.strip() == m.claude_reason).mean() * 100), "%")
print("Alternative - Claude agrees with you:", round((m.human_alternative.astype(str).str.strip() == m.claude_alternative).mean() * 100), "%")
print("\nDisagreements:"); print(m[hr != m.claude_returned][["gid", "text", "human_returned (Y/N/U)", "claude_returned", "codebook_ret"]].to_string())
