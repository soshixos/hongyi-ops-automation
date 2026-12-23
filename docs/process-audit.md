# Audit Proses — Back Office PT Hongyi Asset Manajemen (Simulasi, Des 2026)

> Dokumen ini adalah **latihan audit proses** untuk prototipe. Proses dan angka
> didasarkan pada 3 dokumen, 3 tiket, dan 3 SOP sample di `data/` — **bukan**
> observasi langsung di operasional PT Hongyi. Semua estimasi waktu diberi
> label ESTIMASI dan harus divalidasi dengan observasi nyata sebelum dipakai
> sebagai janji perbaikan.

## 1. AS-IS (manual, hari ini)

```mermaid
flowchart LR
    A[Dokumen masuk\nemail / WhatsApp] --> B[Staff baca &\nketik ulang ke Sheets]
    B --> C{Data lengkap?}
    C -- Tidak --> D[Tanya balik via chat\ntunggu 1-2 hari]
    C -- Ya --> E[Print / forward\nke approver]
    E --> F{Disetujui?}
    F -- Tidak --> D
    F -- Ya --> G[Finance proses\nmanual, 2 hari kerja]
    D --> B
```

Tiket CS mengikuti pola yang sama: dibaca satu per satu, dikategorikan dari
ingatan staff, dibalas manual, dan tidak ada log SLA.

## 2. TO-BE (dengan 3 workflow prototipe ini)

```mermaid
flowchart LR
    A[Webhook: dokumen/\ntiket/pertanyaan masuk] --> B[LLM ekstrak /\nklasifikasi JSON]
    B --> C{Validasi &\nconfidence >= 0.8?}
    C -- Tidak --> D[Slack: minta\nreview manusia]
    C -- Ya --> E[Append ke Sheets\n+ route ke tim + SLA]
    D --> E
    E --> F[Portal: dashboard\napproval, tiket, biaya]
```

## 3. Bottleneck yang ditemukan (dari sample)

| # | Bottleneck | Bukti dari sample | Solusi di prototipe |
|---|-----------|-------------------|---------------------|
| 1 | Pengetikan ulang data dokumen ke Sheets | Invoice, pengajuan dana, kontrak semua tiba sebagai teks/file bebas | Workflow 01: LLM ekstrak ke JSON terstruktur, append otomatis |
| 2 | Tidak ada gerbang review untuk data ragu-ragu | Ekstraksi bisa salah (mis. nomor/tanggal) | IF confidence < 0,8 → Slack approval, status `needs_human_review` |
| 3 | Tiket tidak dikategorikan & tanpa SLA | 3 tiket sample: komplain dana, permintaan sales, error rekonsiliasi — semua butuh pemilik berbeda | Workflow 02: klasifikasi + routing + deadline SLA + draft balasan |
| 4 | Jawaban SOP bergantung pada ingatan staff | 3 SOP tersebar sebagai dokumen terpisah | Workflow 03: RAG — jawaban selalu disertai citation SOP |
| 5 | Tidak ada visibilitas biaya/akurasi | Tidak ada log token atau akurasi | `cost.py` + `run_log.json` + portal: biaya & akurasi per run |

## 4. Estimasi dampak (ESTIMASI dari sample run — bukan data produksi)

| Tugas | AS-IS (manual, estimasi) | TO-BE (dengan workflow, estimasi) |
|-------|--------------------------|-----------------------------------|
| Input 1 dokumen ke Sheets | ±15 menit (baca + ketik + cek) | ±1 menit (review hasil ekstraksi) |
| Triase + balasan awal 1 tiket | ±10 menit | ±1 menit (review draft balasan) |
| Jawab pertanyaan SOP | ±5–10 menit (cari dokumen) | < 1 menit (jawaban + citation) |
| Tingkat kesalahan ketik ulang | ±3–5% (estimasi umum industri) | < 1% setelah review manusia pada confidence rendah |

**Cara membaca tabel ini di interview:** "Ini estimasi dari sample run
prototipe saya, bukan hasil produksi — angka pastinya harus diukur dulu
selama 2 minggu observasi di proses nyata."

## 5. Prinsip desain (sesuai lowongan)
- **No over-engineering:** mulai dari webhook + Sheets + Slack, bukan
  membangun sistem baru dari nol.
- **Human-in-the-loop:** confidence rendah selalu ke manusia, bukan
  auto-approve.
- **Terukur:** setiap run mencatat biaya token dan akurasi sample, jadi
  ROI otomasi bisa dihitung sebelum scale-up.
- **Bisa dilatih ke user non-teknis:** SOP search lewat chat biasa,
  approval lewat Slack — tanpa perlu membuka n8n.
