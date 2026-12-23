"""Token / cost estimation log (ESTIMATE, not a bill).

Token count is approximated as characters/4 for Indonesian text.
Prices below are rough public list prices (Dec 2026) for gpt-4o-mini-class
models: ~$0.15 / 1M input tokens, ~$0.60 / 1M output tokens.
If the real OpenAI path is used, replace these with the actual usage
figures from the API response.
"""
import json

INPUT_USD_PER_1M = 0.15
OUTPUT_USD_PER_1M = 0.60
USD_TO_IDR = 16000


def estimate_tokens(text):
    return max(1, len(text) // 4)


class CostTracker:
    def __init__(self):
        self.entries = []

    def record(self, step, input_text, output_text, mode):
        in_tok = estimate_tokens(input_text)
        out_tok = estimate_tokens(output_text)
        cost_usd = (in_tok * INPUT_USD_PER_1M + out_tok * OUTPUT_USD_PER_1M) / 1_000_000
        entry = {"step": step, "mode": mode,
                 "input_tokens_est": in_tok, "output_tokens_est": out_tok,
                 "cost_usd_est": round(cost_usd, 6),
                 "cost_idr_est": round(cost_usd * USD_TO_IDR, 2)}
        self.entries.append(entry)
        return entry

    def summary(self):
        total_usd = round(sum(e["cost_usd_est"] for e in self.entries), 6)
        return {"entries": self.entries,
                "total_cost_usd_est": total_usd,
                "total_cost_idr_est": round(total_usd * USD_TO_IDR, 2),
                "note": "ESTIMATE — token counts are chars/4 approximations; "
                        "rule_based_fallback mode costs $0 in reality, the "
                        "figure above is what the same calls would cost via "
                        "a gpt-4o-mini-class API."}
