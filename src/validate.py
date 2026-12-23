"""JSON-schema-style validation (stdlib only, no jsonschema dependency).

Each validator returns (ok: bool, errors: list[str]).
"""


def validate_document(result):
    errors = []
    fields = result.get("fields") or result
    if not fields.get("doc_type") or fields.get("doc_type") == "unknown":
        errors.append("doc_type is missing or unknown")
    if not fields.get("nomor"):
        errors.append("nomor dokumen tidak ditemukan")
    if not fields.get("total"):
        errors.append("total/nilai tidak ditemukan")
    if "confidence" in result and not (0 <= result["confidence"] <= 1):
        errors.append("confidence di luar rentang 0-1")
    return (not errors, errors)


def validate_ticket(result):
    errors = []
    if result.get("category") not in ("komplain_settlement", "permintaan_sales",
                                      "error_sistem", "umum"):
        errors.append(f"category tidak dikenal: {result.get('category')}")
    if result.get("priority") not in ("tinggi", "sedang", "rendah"):
        errors.append(f"priority tidak dikenal: {result.get('priority')}")
    if not result.get("draft_reply"):
        errors.append("draft_reply kosong")
    return (not errors, errors)


def validate_sop_answer(result):
    errors = []
    if not result.get("answer"):
        errors.append("answer kosong")
    if not result.get("citations"):
        errors.append("tidak ada citation (jawaban tanpa sumber SOP)")
    return (not errors, errors)
