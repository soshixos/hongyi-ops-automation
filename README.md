🌐 Live demo: https://soshixos.github.io/hongyi-ops-automation/
💻 Repo: https://github.com/soshixos/hongyi-ops-automation

# Hongyi Ops Automation — Prototipe

> **English summary:** A working prototype of three n8n automation workflows
> for an asset-management back office (document intake, ticket triage, SOP
> RAG Q&A), plus a Python mirror that runs the same logic offline with no API
> key. Built December 2026 by Yuni Agung Saputra to demonstrate n8n +
> automation skills for the AI Automation Engineer role at PT Hongyi Asset
> Manajemen. It is a prototype — not employment, not production, and not real
> company data.

## Penjelasan jujur (baca dulu)

Prototipe ini dibuat **Desember 2026** sebagai bukti skill untuk melamar
**AI Automation Engineer — PT Hongyi Asset Manajemen** (Glints, Bekasi).
Prototipe ini **BUKAN**:
- pengalaman kerja di PT Hongyi atau perusahaan manapun,
- sistem produksi yang sedang berjalan,
- data operasional nyata (semua dokumen/tiket/SOP di `data/` adalah sample
  fiktif yang saya tulis untuk keperluan demo).

Yang **BENAR** dari prototipe ini:
- 3 workflow n8n dalam format JSON yang valid dan bisa di-import.
- Mirror Python (stdlib saja) yang benar-benar dijalankan — output di
  `outputs/` dihasilkan dari run nyata, bukan ditulis tangan.
- Desainnya memetakan tugas-tugas di lowongan ke bukti yang bisa didemo.

## Arsitektur

```mermaid
flowchart LR
    subgraph IN["Masuk"]
        W1[Webhook\nDoc Intake]
        W2[Webhook\nTicket Intake]
        W3[Webhook\nSOP Question]
    end
    subgraph P["Proses"]
        LLM[LLM\nJSON terstruktur]
        CODE[Code: validasi\nrouting SLA, retry]
        VEC[(pgvector\nSOP embeddings)]
    end
    subgraph OUT["Keluar"]
        SHEETS[Google Sheets]
        SLACK[Slack approval\n& notifikasi]
        PORTAL[Portal internal\nportal/index.html]
    end
    W1 --> LLM --> CODE --> SHEETS
    CODE --> SLACK
    W2 --> LLM --> CODE --> SHEETS
    W3 --> VEC --> LLM --> SHEETS
    SHEETS --> PORTAL
```

## Pemetaan lowongan → bukti di prototipe

| Persyaratan lowongan | Bukti di prototipe |
|---|---|
| Audit proses & desain solusi otomasi | `docs/process-audit.md` — AS-IS vs TO-BE, bottleneck, estimasi (diberi label ESTIMASI) |
| Workflow menghubungkan CRM/ERP/Google Workspace/Slack/database/ticketing via REST API + webhook | 3 workflow n8n: webhook → LLM → Sheets + Slack (node CRM/ERP bisa ditukar dengan node HTTP Request yang sama polanya) |
| Integrasi LLM: ekstraksi dokumen, klasifikasi tiket, ringkasan, draft balasan, AI agent internal | Workflow 01 (ekstraksi), 02 (klasifikasi + draft), 03 (agen SOP) — prompt terstruktur, output JSON konsisten |
| Custom script untuk transformasi/validasi/logika yang tidak bisa di-no-code | `src/validate.py`, `src/retry.py`, Code node di n8n (routing SLA) |
| Retry, fallback, alerting; monitor kuota API, biaya token, akurasi output | `src/retry.py` (exponential backoff + fallback + alert), `src/cost.py` (estimasi token/biaya), `run_log.json` (akurasi sample) |
| Python + REST API, JSON, webhook, OAuth2/API key; SQL + Sheets/Airtable/CRM | `src/` Python stdlib; n8n memakai OAuth2 Google/Slack, API key OpenAI; workflow 03 memakai Postgres/pgvector |
| Terjemahkan keluhan ops tak terstruktur jadi flowchart + solusi terukur | `docs/process-audit.md` |
| Plus: low-code internal app builder | `portal/index.html` — dashboard internal single-file |
| Plus: Docker + self-hosted n8n | `n8n/docker-compose.yml` (n8n + Postgres pgvector) |
| Plus: RAG / vector DB untuk pencarian SOP | Workflow 03 (pgvector + citations) |
| Plus: training user non-teknis | Approval via Slack, tanya SOP via chat biasa — tanpa membuka n8n (lihat skrip demo) |

## Cara menjalankan (demo Python, tanpa API key)

```bash
cd hongyi-ops-automation
python3 src/main.py --demo                 # semua 3 workflow
python3 src/main.py --workflow doc         # hanya workflow 1
python3 src/main.py --workflow ticket      # hanya workflow 2
python3 src/main.py --workflow sop         # hanya workflow 3
```

Tanpa API key, langkah LLM memakai **rule-based fallback** (regex + keyword)
yang diberi label jelas `"mode": "rule_based_fallback"` di setiap output —
**itu bukan LLM sungguhan**. Dengan `OPENAI_API_KEY` di environment,
langkah yang sama memanggil API OpenAI (`gpt-4o-mini`, output JSON).
Lihat `src/llm.py` untuk detailnya.

Output run tersimpan di `outputs/`:
`sheets.csv`, `approvals.json`, `tickets_triaged.json`, `sop_answers.json`,
`run_log.json`, `cost_report.json`.

## Cara import ke n8n

Lihat `n8n/README.md`. Ringkasnya: `docker compose up -d` di folder `n8n`,
buka http://localhost:5678, import ketiga file `workflow-*.json`, isi
kredensial (OpenAI, Google Sheets, Slack, Postgres), ganti placeholder
`REPLACE_WITH_*`, lalu aktifkan. Workflow memakai node LLM OpenAI — bisa
diganti ke node Google AI (Gemini) dengan prompt dan output JSON yang sama.

## Cara melihat portal

```bash
cd hongyi-ops-automation
python3 src/main.py --demo        # isi outputs/ dulu
python3 -m http.server 8000       # lalu buka http://localhost:8000/portal/
```
(Portal membaca `outputs/*.json` via fetch, jadi butuh server statis —
membuka file HTML langsung dari disk akan gagal memuat data.)

## Skrip demo interview (3 menit)

1. **(30 dtk)** "Lowongan ini butuh orang yang bisa mengaudit proses lalu
   membangun otomasi yang tidak over-engineered. Saya membangun prototipe
   ini — tiga workflow untuk back office asset management — supaya saya bisa
   menunjukkan cara saya berpikir, bukan cuma klaim di CV."
2. **(60 dtk)** Jalankan `python3 src/main.py --demo`. Tunjukkan: invoice
   diekstrak ke Sheets, tiket komplain diklasifikasi `tinggi` + di-route ke
   CS/Finance dengan SLA 1 jam + draft balasan, pertanyaan SOP dijawab
   dengan citation.
3. **(60 dtk)** Buka portal: tunjukkan antrian approval (confidence < 0,8
   selalu ke manusia) dan panel biaya/akurasi. "Setiap run mencatat biaya
   token dan akurasi, jadi ROI-nya bisa dihitung sebelum scale-up."
4. **(30 dtk)** Buka n8n workflow JSON di editor / diagram: "Logika yang
   sama ada sebagai workflow n8n yang bisa di-import — webhook, LLM node,
   Sheets, Slack — plus docker-compose untuk self-hosted n8n."
5. **Penutup jujur:** "Ini prototipe yang saya bangun Desember 2026 untuk
   belajar n8n dan mendemonstrasikan skill — bukan pengalaman kerja atau
   sistem produksi. Kalau ada akses ke proses nyata, langkah pertama saya
   adalah observasi 2 minggu sebelum mengotomasi apa pun."

## Keterbatasan (jujur)

- Workflow n8n adalah template JSON yang valid — **belum dijalankan live**
  di n8n; butuh kredensial API + n8n aktif (langkah ada di `n8n/README.md`).
- Demo Python tanpa API key memakai fallback rule-based — bagus untuk
  menunjukkan alur end-to-end, tapi **bukan bukti kemampuan LLM**.
  Bukti LLM yang sebenarnya hanya ada kalau dijalankan dengan API key.
- Data sample fiktif; estimasi waktu/error di `docs/process-audit.md`
  adalah estimasi, bukan hasil pengukuran produksi.
- Integrasi CRM/ERP/WhatsApp/LINE belum dibangun — polanya sama dengan
  node HTTP Request/webhook di workflow yang ada, tapi konektor spesifiknya
  belum diuji.
- Belum ada autentikasi di portal (dashboard demo statis) dan belum ada
  test suite otomatis — hanya verifikasi run manual (lihat bawah).

## Verifikasi yang sudah dijalankan (23 Des 2026)

```bash
python3 src/main.py --demo            # exit 0, semua file outputs/ terisi
python3 -m json.tool n8n/workflow-01-doc-intake.json   # valid
python3 -m json.tool n8n/workflow-02-ticket-triage.json # valid
python3 -m json.tool n8n/workflow-03-sop-rag.json       # valid
python3 -m py_compile src/*.py       # OK
```
