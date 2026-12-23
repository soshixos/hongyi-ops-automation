# n8n — cara import workflow

## 1. Jalankan n8n (self-hosted, Docker)
```bash
cd n8n
docker compose up -d
```
Buka http://localhost:5678 — login `admin` / `changeme`
(ganti password sebelum dipakai serius).

Tanpa Docker, bisa juga pakai n8n Cloud (trial) — file JSON yang sama
tetap bisa di-import.

## 2. Import workflow
1. Di n8n, klik **Workflows → ⋯ → Import from File**.
2. Pilih `workflow-01-doc-intake.json` (ulangi untuk 02 dan 03).
3. n8n akan menampilkan node dengan kredensial kosong — isi:
   - **OpenAI account** (atau ganti node LLM ke Gemini — lihat catatan di bawah)
   - **Google Sheets account** (OAuth2) + ganti `REPLACE_WITH_YOUR_SHEET_ID`
     dengan ID Google Sheet Anda
   - **Slack account** + sesuaikan nama channel (`#finance-approval`, `#cs-triage`)
   - Workflow 03: **Postgres** (host `postgres`, user `n8n`, db `n8n` —
     sudah tersedia dari docker-compose) + jalankan ingestion SOP sekali
     (embed `data/sop/*.md` ke tabel `sop_documents` dengan
     `text-embedding-3-small`).
4. Klik **Execute workflow** untuk test, lalu **Active** untuk mengaktifkan
   webhook (URL webhook aktif tampil di node Webhook).

## 3. Test cepat (setelah aktif)
```bash
curl -X POST http://localhost:5678/webhook/doc-intake \
  -H 'Content-Type: application/json' \
  -d '{"filename":"invoice-01-vendor.txt","text":"<isi dokumen>"}'

curl -X POST http://localhost:5678/webhook/ticket-intake \
  -H 'Content-Type: application/json' \
  -d '{"ticket_id":"TKT-TEST-001","text":"<isi tiket>"}'

curl -X POST http://localhost:5678/webhook/sop-ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Berapa batas pengajuan dana yang cukup disetujui atasan langsung?"}'
```

## Catatan jujur
- File-file ini adalah **template workflow yang valid sebagai JSON n8n**
  (sudah dicek dengan `python3 -m json.tool`), **bukan deployment
  produksi yang sedang live**. Agar benar-benar jalan, butuh kredensial
  API (OpenAI/Gemini, Google, Slack) dan n8n yang aktif — langkahnya di atas.
- Node LLM di sini memakai OpenAI `gpt-4o-mini`. Kalau hanya ada Gemini,
  ganti node `@n8n/n8n-nodes-langchain.openAi` dengan
  `@n8n/n8n-nodes-langchain.googleAi` (model `gemini-2.0-flash`) dan
  kredensial Google AI — struktur prompt dan output JSON-nya sama.
- Mirror Python di `../src/` menjalankan logika yang sama tanpa API key
  (fallback rule-based, diberi label jelas) — untuk demo offline.
