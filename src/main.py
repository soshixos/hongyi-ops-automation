#!/usr/bin/env python3
"""Hongyi Ops Automation — Python mirror of the 3 n8n workflows.

Usage (from project root):
    python3 src/main.py --demo              # run all 3 workflows on sample data
    python3 src/main.py --workflow doc      # only workflow 1 (doc intake)
    python3 src/main.py --workflow ticket   # only workflow 2 (ticket triage)
    python3 src/main.py --workflow sop      # only workflow 3 (SOP Q&A / RAG)

Stdlib only — no pip install, no API key needed to demo. Without an
OPENAI_API_KEY the LLM steps use the clearly-labelled rule-based fallback
in llm.py (NOT a real LLM). Outputs land in outputs/.
"""
import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from llm import LLMClient, fallback_extract_document as fallback_extract  # noqa: E402
from validate import (validate_document, validate_ticket,  # noqa: E402
                      validate_sop_answer)
from retry import run_with_retry, AlertLog  # noqa: E402
from cost import CostTracker       # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs")
RUN_ID = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def read(rel):
    with open(os.path.join(DATA, rel), encoding="utf-8") as f:
        return f.read()


def write_json(name, obj):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def workflow_doc(llm, alerts, costs):
    """Workflow 1 — Doc intake: extract -> validate -> review gate -> Sheets."""
    print("\n== Workflow 01: Doc Intake ==")
    files = ["invoices/invoice-01-vendor.txt",
             "invoices/pengajuan-dana-01.md",
             "invoices/kontrak-01.txt"]
    rows, approvals = [], []
    for rel in files:
        text = read(rel)
        fname = os.path.basename(rel)
        result = run_with_retry(
            lambda t=text, f=fname: llm.extract_document(t, f),
            fallback_fn=lambda t=text, f=fname: fallback_extract(t, f),
            alert_log=alerts, label=f"extract:{fname}")
        costs.record(f"doc:{fname}", text, json.dumps(result, ensure_ascii=False),
                     result.get("mode", "unknown"))
        ok, errors = validate_document(result)
        status = "approved_auto" if (ok and not result.get("needs_human_review")) \
            else "needs_human_review"
        if not ok:
            alerts.alert(f"validation failed for {fname}: {errors}", level="error")
        row = {"run_id": RUN_ID, "file": fname,
               "doc_type": result["fields"].get("doc_type"),
               "nomor": result["fields"].get("nomor"),
               "tanggal": result["fields"].get("tanggal"),
               "total": result["fields"].get("total"),
               "confidence": result.get("confidence"),
               "mode": result.get("mode"), "status": status,
               "validation_errors": "; ".join(errors)}
        rows.append(row)
        if status == "needs_human_review":
            approvals.append({"type": "doc_review", "file": fname,
                              "reason": "confidence < 0.8 atau validasi gagal",
                              "fields": result["fields"],
                              "confidence": result.get("confidence"),
                              "status": "pending"})
        print(f"  {fname}: {row['doc_type']} | {row['nomor']} | "
              f"{row['total']} | conf={row['confidence']} | {status}")
    return rows, approvals


def workflow_ticket(llm, alerts, costs):
    """Workflow 2 — Ticket triage: classify -> SLA route -> draft reply."""
    print("\n== Workflow 02: Ticket Triage ==")
    files = ["tickets/ticket-01-komplain-cs.md",
             "tickets/ticket-02-sales.md",
             "tickets/ticket-03-backoffice.md"]
    results = []
    for rel in files:
        text = read(rel)
        ticket_id = next((m.group(0) for l in text.splitlines()
                          for m in [re.search(r"TKT-\d+-\d+", l)] if m), "?")
        result = run_with_retry(
            lambda t=text, i=ticket_id: llm.classify_ticket(t, i),
            alert_log=alerts, label=f"classify:{ticket_id}")
        costs.record(f"ticket:{ticket_id}", text,
                     json.dumps(result, ensure_ascii=False),
                     result.get("mode", "unknown"))
        ok, errors = validate_ticket(result)
        if not ok:
            alerts.alert(f"validation failed for {ticket_id}: {errors}", level="error")
        route = {"komplain_settlement": "CS + Finance (settlement)",
                 "permintaan_sales": "Sales",
                 "error_sistem": "IT + Back Office",
                 "umum": "CS"}.get(result["category"], "CS")
        entry = {"run_id": RUN_ID, "ticket_id": ticket_id,
                 "category": result["category"], "priority": result["priority"],
                 "sentiment": result["sentiment"],
                 "sla_hours": result["sla_hours"], "routed_to": route,
                 "confidence": result.get("confidence"),
                 "mode": result.get("mode"), "valid": ok,
                 "draft_reply": result["draft_reply"]}
        results.append(entry)
        print(f"  {ticket_id}: {entry['category']} | {entry['priority']} | "
              f"SLA {entry['sla_hours']}h -> {route}")
    return results


SOP_QUESTIONS = [
    "Berapa batas pengajuan dana yang cukup disetujui atasan langsung saja?",
    "Berapa lama maksimal komplain nasabah soal dana harus ditanggapi?",
    "Invoice vendor di atas Rp 10 juta harus disetujui siapa?",
]


def workflow_sop(llm, alerts, costs):
    """Workflow 3 — SOP Q&A (RAG stand-in): retrieve -> answer with citations."""
    print("\n== Workflow 03: SOP RAG Q&A ==")
    sop_docs = [(f, read(f"sop/{f}")) for f in
                ["sop-pengajuan-dana.md", "sop-penanganan-komplain.md",
                 "sop-approval-invoice.md"]]
    answers = []
    for q in SOP_QUESTIONS:
        result = run_with_retry(
            lambda qq=q: llm.answer_sop(qq, sop_docs),
            alert_log=alerts, label="sop_answer")
        costs.record("sop_qa", q, json.dumps(result, ensure_ascii=False),
                     result.get("mode", "unknown"))
        ok, errors = validate_sop_answer(result)
        if not ok:
            alerts.alert(f"SOP answer validation failed: {errors}", level="error")
        entry = {"run_id": RUN_ID, "question": q,
                 "answer": result["answer"], "citations": result["citations"],
                 "confidence": result.get("confidence"),
                 "retrieval_score": result.get("retrieval_score"),
                 "mode": result.get("mode"), "valid": ok}
        answers.append(entry)
        print(f"  Q: {q}\n     A: {entry['answer'][:120]}... [{entry['citations']}]")
    return answers


def main():
    ap = argparse.ArgumentParser(description="Hongyi Ops Automation demo")
    ap.add_argument("--demo", action="store_true", help="run all 3 workflows")
    ap.add_argument("--workflow", choices=["doc", "ticket", "sop"],
                    help="run a single workflow")
    args = ap.parse_args()
    if not args.demo and not args.workflow:
        ap.error("use --demo or --workflow doc|ticket|sop")

    os.makedirs(OUT, exist_ok=True)
    llm = LLMClient()
    alerts, costs = AlertLog(), CostTracker()
    print(f"Run {RUN_ID} | LLM mode: {llm.mode}"
          + (" (no API key — rule-based fallback, NOT a real LLM)"
             if llm.mode == "rule_based_fallback" else ""))

    which = ["doc", "ticket", "sop"] if args.demo else [args.workflow]
    sheets_rows, approvals, tickets, sop_answers = [], [], [], []
    if "doc" in which:
        sheets_rows, approvals = workflow_doc(llm, alerts, costs)
    if "ticket" in which:
        tickets = workflow_ticket(llm, alerts, costs)
    if "sop" in which:
        sop_answers = workflow_sop(llm, alerts, costs)

    # --- persist outputs (only the workflows that ran) ---
    if sheets_rows:
        with open(os.path.join(OUT, "sheets.csv"), "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(sheets_rows[0].keys()))
            w.writeheader()
            w.writerows(sheets_rows)
    if approvals:
        write_json("approvals.json", approvals)
    elif "doc" in which:
        write_json("approvals.json", [])
    if tickets:
        write_json("tickets_triaged.json", tickets)
    if sop_answers:
        write_json("sop_answers.json", sop_answers)

    # Accuracy on the labelled sample data (expected values are in the data
    # files' "diharapkan" notes — this is a demo-set check, not production).
    expected = {"TKT-2026-1187": ("komplain_settlement", "tinggi"),
                "TKT-2026-1188": ("permintaan_sales", "sedang"),
                "TKT-2026-1189": ("error_sistem", "tinggi")}
    correct = sum(1 for t in tickets
                  if expected.get(t["ticket_id"]) == (t["category"], t["priority"]))
    accuracy = round(correct / len(expected), 2) if tickets else None

    run_log = {"run_id": RUN_ID, "llm_mode": llm.mode,
               "workflows_run": which,
               "docs_processed": len(sheets_rows),
               "tickets_triaged": len(tickets),
               "sop_questions_answered": len(sop_answers),
               "approvals_pending": len(approvals),
               "ticket_accuracy_on_labelled_sample": accuracy,
               "alerts": alerts.alerts}
    write_json("run_log.json", run_log)
    write_json("cost_report.json", costs.summary())

    print(f"\nDone. Docs={len(sheets_rows)} tickets={len(tickets)} "
          f"sop={len(sop_answers)} pending_approvals={len(approvals)} "
          f"ticket_accuracy={accuracy} alerts={len(alerts.alerts)}")
    print(f"Outputs in {OUT}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
