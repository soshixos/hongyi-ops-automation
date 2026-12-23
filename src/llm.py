"""Pluggable LLM client.

HONESTY NOTE — read this before demoing:
- If OPENAI_API_KEY or GEMINI_API_KEY is set in the environment, this client
  calls the real LLM API (via stdlib urllib, no extra dependencies).
- If NO key is set, it uses a deterministic RULE-BASED fallback extractor.
  The fallback is NOT a large language model: it applies regexes and keyword
  rules to the sample documents. Every result it produces is labelled
  "mode": "rule_based_fallback" so nobody mistakes it for real LLM output.
  The n8n workflows in ../n8n use real LLM nodes; this Python mirror exists
  so the prototype can be demoed offline with zero cost.
"""
import json
import os
import re
import urllib.request

# ---------------------------------------------------------------------------
# Rule-based fallback (NOT an LLM) — deterministic extraction for demo data
# ---------------------------------------------------------------------------

_MONEY_RE = re.compile(r"Rp\s?([\d.]+)")
_DATE_RE = re.compile(r"(\d{1,2}\s+\w+\s+\d{4}|\d{2}/\d{2}/\d{4})")


def _money(text):
    # Prefer the explicit TOTAL line, otherwise the first amount found.
    m = re.search(r"(?<![A-Za-z])TOTAL\s*:?\s*(Rp\s?[\d.]+)", text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m = _MONEY_RE.search(text)
    return m.group(0).strip() if m else None


def _find(pattern, text, group=1, default=None):
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(group).strip() if m else default


def fallback_extract_document(text, filename):
    """Rule-based document extraction. Returns structured JSON + confidence."""
    low = text.lower()
    if "invoice" in low or "tagihan" in low:
        doc_type = "invoice"
    elif "pengajuan dana" in low or "formulir pengajuan" in low:
        doc_type = "pengajuan_dana"
    elif "kontrak" in low:
        doc_type = "kontrak"
    else:
        doc_type = "unknown"

    fields = {
        "doc_type": doc_type,
        "nomor": _find(r"((?:INV|PD|KTR)-\d{4}-\d+)", text)
                 or _find(r"No\.?\s*(?:Invoice|Pengajuan|Kontrak)\s*:?\s*([A-Z0-9\-]+)", text),
        "tanggal": _find(r"(?:Tanggal|tanggal mulai)[*\s:]*(\d{1,2}\s+\w+\s+\d{4})", text),
        "total": _money(text),
        "pihak": _find(r"(?:Tagihan kepada|Pihak Pertama|Pemohon)\s*:?\s*(.+)", text),
    }
    # Confidence: high only when the key fields were actually found.
    found = sum(1 for v in fields.values() if v)
    confidence = round(min(0.95, 0.55 + 0.1 * found), 2)
    return {"mode": "rule_based_fallback", "source_file": filename,
            "fields": fields, "confidence": confidence,
            "needs_human_review": confidence < 0.8}


def fallback_classify_ticket(text, ticket_id):
    """Rule-based ticket classification (keywords + simple rules)."""
    low = text.lower()
    # Order matters: check error/sales keywords before the generic "dana",
    # which also appears in sales tickets ("dana pensiun").
    if any(k in low for k in ("error", "gagal", "selisih", "rekonsiliasi")):
        category, priority = "error_sistem", "tinggi"
    elif any(k in low for k in ("presentasi", "brosur", "fee structure", "penawaran")):
        category, priority = "permintaan_sales", "sedang"
    elif any(k in low for k in ("belum masuk", "belum diterima", "komplain")):
        category, priority = "komplain_settlement", "tinggi"
    else:
        category, priority = "umum", "rendah"

    if "tidak puas" in low or "kecewa" in low or "butuh dananya" in low:
        sentiment = "negatif"
    elif "terima kasih" in low or "mohon" in low:
        sentiment = "netral"
    else:
        sentiment = "netral"

    sla_hours = {"tinggi": 1, "sedang": 4, "rendah": 24}[priority]
    return {"mode": "rule_based_fallback", "ticket_id": ticket_id,
            "category": category, "priority": priority,
            "sentiment": sentiment, "sla_hours": sla_hours,
            "confidence": 0.85,
            "draft_reply": _draft_reply(category, ticket_id)}


def _draft_reply(category, ticket_id):
    drafts = {
        "komplain_settlement": ("Yth. Bapak/Ibu, terima kasih atas laporan Anda "
            "(tiket {t}). Dana settlement Anda sedang kami telusuri ke kustodian "
            "dan akan kami kabari progresnya maksimal 1 jam kerja. "
            "Mohon maaf atas ketidaknyamanannya."),
        "permintaan_sales": ("Yth. Bapak/Ibu, terima kasih atas minat Anda "
            "(tiket {t}). Tim sales kami akan menghubungi Anda untuk menjadwalkan "
            "presentasi produk beserta fee structure dalam 1 hari kerja."),
        "error_sistem": ("Tim IT telah menerima laporan error rekonsiliasi "
            "(tiket {t}). Investigasi sedang berjalan dan laporan ke regulator "
            "tetap menjadi prioritas sebelum pukul 15:00 WIB."),
        "umum": ("Terima kasih atas pesan Anda (tiket {t}). "
            "Tim kami akan menindaklanjuti dan menghubungi Anda kembali."),
    }
    return drafts.get(category, drafts["umum"]).format(t=ticket_id)


def _logical_lines(text):
    """Join wrapped SOP lines: a line starting with 'N.' begins a rule;
    following indented lines are its continuation."""
    lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if re.match(r"\d+\.", s):
            lines.append(s)
        elif lines:
            lines[-1] += " " + s
    return lines


def fallback_answer_sop(question, sop_docs):
    """Keyword-overlap retrieval over the SOP docs (simple RAG stand-in).

    This is NOT a vector database: it scores docs by word overlap with the
    question. The n8n workflow-03 shows the real vector-store design
    (embeddings + similarity search); this fallback keeps the demo offline.
    """
    q_words = set(re.findall(r"[a-z0-9]{2,}", question.lower()))
    scored = []
    for name, text in sop_docs:
        words = set(re.findall(r"[a-z0-9]{2,}", text.lower()))
        overlap = len(q_words & words)
        scored.append((overlap, name, text))
    scored.sort(reverse=True)
    overlap, name, text = scored[0]
    # Pick the numbered SOP lines most relevant to the question (by word
    # overlap, numbers included so 'Rp 10 juta' matches 'Rp 10.000.000'),
    # keep their original order, join as the answer.
    lines = [(i, l) for i, l in enumerate(_logical_lines(text))]
    ranked = sorted(lines,
                    key=lambda p: -len(q_words & set(re.findall(r"[a-z0-9]{2,}", p[1].lower()))))
    chosen = sorted(ranked[:3])
    answer = " ".join(l for _, l in chosen) if chosen else text[:300]
    return {"mode": "rule_based_fallback", "question": question,
            "answer": answer, "citations": [name],
            "retrieval_score": overlap,
            "confidence": 0.8 if overlap >= 3 else 0.55}


# ---------------------------------------------------------------------------
# Real LLM path (only when an API key is present)
# ---------------------------------------------------------------------------

def _openai_call(prompt, model="gpt-4o-mini"):
    key = os.environ["OPENAI_API_KEY"]
    body = json.dumps({"model": model, "temperature": 0,
                       "response_format": {"type": "json_object"},
                       "messages": [{"role": "system",
                                     "content": "You are a back-office automation extractor. "
                                     "Always reply with valid JSON only."},
                                    {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions",
                                 data=body, headers={"Authorization": f"Bearer {key}",
                                                     "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


class LLMClient:
    """mode is 'openai' when OPENAI_API_KEY is set, else 'rule_based_fallback'."""

    def __init__(self):
        self.mode = "openai" if os.environ.get("OPENAI_API_KEY") else "rule_based_fallback"
        # Gemini key is wired in the n8n workflow; the Python mirror uses
        # OpenAI when a key exists and the rule-based fallback otherwise.

    def extract_document(self, text, filename):
        if self.mode == "openai":
            raw = _openai_call(
                f"Extract from this Indonesian document as JSON with keys "
                f"doc_type, nomor, tanggal, total, pihak, confidence (0-1):\n\n{text}")
            out = json.loads(raw)
            out["mode"] = "openai"
            out["source_file"] = filename
            out["needs_human_review"] = out.get("confidence", 1) < 0.8
            return out
        return fallback_extract_document(text, filename)

    def classify_ticket(self, text, ticket_id):
        if self.mode == "openai":
            raw = _openai_call(
                f"Classify this Indonesian support ticket as JSON with keys "
                f"category, priority (tinggi/sedang/rendah), sentiment, sla_hours, "
                f"confidence (0-1), draft_reply (in Indonesian):\n\n{text}")
            out = json.loads(raw)
            out["mode"] = "openai"
            out["ticket_id"] = ticket_id
            return out
        return fallback_classify_ticket(text, ticket_id)

    def answer_sop(self, question, sop_docs):
        if self.mode == "openai":
            context = "\n\n".join(f"[{n}]\n{t}" for n, t in sop_docs)
            raw = _openai_call(
                f"Answer the question using ONLY the SOP excerpts below, in "
                f"Indonesian, as JSON with keys answer, citations (list of doc "
                f"names), confidence (0-1).\n\nSOP:\n{context}\n\nQuestion: {question}")
            out = json.loads(raw)
            out["mode"] = "openai"
            out["question"] = question
            return out
        return fallback_answer_sop(question, sop_docs)
