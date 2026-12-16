# Generator Soal Main Yuk! (AI Editor Studio)

Alat bantu internal **AI Editor** untuk membuat, memvalidasi, merender gambar kartu soal (`980×780` PNG), menggambar ilustrasi kartun animasi 2D AI, membandingkan antar model Gemini, menyunting, dan mengekspor soal untuk game **Main Yuk! Kuis Tebak Gambar**.

Antarmuka disesuaikan dengan tema **Studio Konten Main Yuk!** (`mainyuk_dev`) agar konsisten dan siap diintegrasikan ke Web Admin Main Yuk! yang sedang live.

---

## Ringkasan Fitur Utama

### 1. Generator Soal & Gaya Tebak Gambar Menantang
- **12 Paket Resmi Terpisah per Bahasa**: 10 paket Bahasa Indonesia (`id`), 1 paket English (`en`), dan 1 paket Minangkabau (`min`), dilengkapi **deteksi otomatis lanjutan nomor Volume (`Vol. N`)** sesuai volume terakhir yang sudah terbit.
- **3 Mode Gaya Soal Rebus**:
  - **Campuran (Klasik + Menantang)** *(bawaan)*: memadukan variasi sel 2×2 klasik dan gaya menantang ala *Tebak Gambar* secara bergantian.
  - **Menantang (Tebak Gambar)**: memprioritaskan 3 ikon penuh, balon komik coret posisi (`_ _ ❌KU`, `❌U _ _ _ _`), dan balon tukar huruf langsung (`❌B = H`) tanpa tanda pemisah `+`.
  - **Klasik (2×2 Standar)**: ikon + balon coretan diagonal standar + sel huruf.
- **Mode Campuran Bahasa (`ID + EN`)**: menggabungkan minimal 1 ikon berbahasa Inggris dan 1 ikon berbahasa Indonesia dalam 1 soal rebus dengan jawaban Bahasa Indonesia.
- **Tanpa Pengulangan Ikon**: penyusun rebus (`rebus_solver.py`) melarang pengulangan `kode_hex` ikon di seluruh 20 soal dalam satu volume (termasuk saat *Buat Ulang* 1 soal).
- **Tema Soal Opsional & Preset Prompt Catatan AI**: field tema opsional (otomatis mengikuti nama paket bila kosong) + 6 chip preset prompt siap klik.
- **Tampilan Loading Ber-Timer**: menampilkan timer live (`00:01`), estimasi waktu, progress bar, dan 4 tahap proses saat generate berjalan.

### 2. Multi-Model Gemini Auto-Failover & Monitor Sisa Kuota Token
- **Rantai Multi-Model Gemini Otomatis**: mendukung urutan banyak model (`gemini-3.1-flash-lite` → `gemini-3.5-flash-lite` → `gemini-2.5-flash-lite` → `gemini-3.5-flash` → `gemini-3.6-flash` → `gemini-flash-lite-latest`, plus tambah model custom).
- **Auto-Failover Tanpa Henti**: jika model utama kehabisan kuota harian atau mengembalikan HTTP `429` (`RESOURCE_EXHAUSTED`) / `503` / `404`, sistem otomatis menandai model tersebut **Kuota Habis (Auto-Skip)**, mencatat riwayat failover, dan langsung melanjutkan ke model Gemini berikutnya di seluruh fitur editor AI (Generate Volume, Buat Ulang Soal, Gambar Kartun AI, dan Compare).
- **Informasi Sisa Token Real-Time**: tampil di **Sidebar kiri**, halaman **`1. Atur Ketentuan`**, dan halaman **`4. Model AI & Compare`** — menampilkan model aktif saat ini, total token terpakai (`input` + `output`), **sisa kuota token & persentase (%)**, jumlah panggilan hari ini, serta kontrol ubah prioritas/batas kuota/reset harian.

### 3. Compare & Screenshot (SS) Hasil Antar Model Gemini
- Halaman **`4. Model AI & Compare`** (`/models`) memungkinkan editor memilih **2–4 model Gemini sekaligus** pada paket, tema, bahasa, dan bank soal `puzzles.sql` yang identik.
- Menampilkan perbandingan side-by-side: **waktu respon**, **token terpakai**, **sisa kuota token**, **jumlah lolos validasi**, **jumlah duplikat bank soal (`0`)**, dan **pratinjau gambar kartu soal PNG**.
- Otomatis merender **Screenshot (SS) PNG side-by-side** yang dapat dilihat langsung dan diunduh 1 klik (`Unduh Screenshot (SS) PNG`).

![Perbandingan 3 Model Gemini Side-by-Side](docs/screenshots/compare_models_ss.png)

### 4. Proteksi Anti-Duplikat Bank Soal `puzzles.sql` (1.190+ Soal)
- File dump bank soal [`puzzles.sql`](puzzles.sql) otomatis diparse (`backend/core/sql_importer.py`) dan disinkronkan ke tabel `existing_questions` saat startup (`AUTO_SYNC_PUZZLES_SQL=true`) — mengekstrak **1.190 jawaban unik** (`primary_answer` + `accepted_answers`).
- Seluruh alur generate (**Generate Volume**, **Buat Ulang 1 Soal**, dan **Compare Antar Model**) memblokir keras setiap kandidat yang jawabannya (setelah normalisasi tanpa spasi/tanda baca/kapitalisasi) sudah ada di `puzzles.sql` atau draf lain.
- Di menu **`3. Pengaturan & Ikon` → `Soal Eksisting`**, tersedia pencarian bank soal, tombol 1-klik **`Sinkronkan puzzles.sql`**, serta impor berkas **`.sql` maupun `.csv`**.

### 5. AI Menggambar Ilustrasi Kartun Animasi 2D & Katalog Ikon (130+ Ikon)
- Di menu **`3. Pengaturan & Ikon` → `Katalog Ikon`**, AI dapat **menggambar sendiri ilustrasi kartun animasi 2D** (berlapis gradasi, *cel-shading*, kilap *highlight*, bayangan bawah lembut, garis tepi kartun `#2B1B17`, latar transparan) dengan pratinjau langsung di atas kanvas `#FDE5C9` dan tombol **Gambar Ulang Variasi**.
- Tersedia tombol 1-klik **`Kartun AI`** di setiap baris tabel katalog untuk mengubah ikon Twemoji lama menjadi ilustrasi kartun 2D, modal **Edit & Simpan** di tengah layar, cari Twemoji standar, serta unggah file `.svg` / `.png` custom.
- **Pewarnaan Ikon Fleksibel**: mode bawaan **Warna Asli Objek** (sesuai warna alami benda/kartun) dengan opsi alih cepat ke **Gaya Merah 4 Warna** pada halaman review maupun pengaturan.

### 6. Alur Review, Skor Seragam, Pindah Soal & Persetujuan Massal
- **Validator Deterministik 7 Aturan (Kode, bukan AI)**: verifikasi gabungan sel rebus = jawaban persis, batas huruf & jumlah kata, deteksi duplikat `puzzles.sql`, anti-kebocoran petunjuk & deskripsi visual netral, validasi varian, kuota ikon polos, dan batas ikon `ambigu`.
- **Skor Seragam per Level & Penomoran Terkunci**:
  - Bawaan: `Mudah = 5`, `Sedang = 7`, `Sulit = 10` (1 Bab 10 soal: `4 Mudah + 4 Sedang + 2 Sulit = 68 poin`; 1 Volume 2 Bab = `136 poin`), dapat diubah di Pengaturan.
  - Saat generate awal, soal diurutkan `Mudah → Sedang → Sulit` bernomor `#1..#10` per Bab. Saat diedit atau dibuat ulang, **nomor `#` terkunci** agar urutan tidak acak.
- **Fitur Pindah Soal Lengkap**:
  - Pindah urutan naik/turun (`↑`/`↓`) dalam 1 Bab.
  - Pindah antar Bab dalam Volume yang sama.
  - Tombol **`Pindah Paket / Vol`** pada tiap-tiap kartu soal untuk memindahkan soal yang salah kategori ke **Volume yang sudah ada** maupun **Volume baru di Jenis Paket lain** (gambar, nomor `#`, dan validasi kedua volume otomatis diperbarui).
- **Tombol `Setujui Semua Soal`** di footer paling bawah halaman `2. Periksa Draf` untuk menyetujui seluruh soal valid sekaligus **tanpa menghilangkan tombol `Setujui` dan `Tolak`** di masing-masing kartu soal.
- **Ekspor Lengkap**: `ZIP (JSON + PNG)`, `ZIP (CSV + PNG)`, `JSON`, `CSV`, serta tombol **`Kirim ke web admin`**.

---

## Struktur Proyek

```text
.
├── .env.example                    # Contoh konfigurasi environment backend
├── puzzles.sql                     # Dump bank soal eksisting Main Yuk! (1.190 jawaban unik)
├── ATTRIBUTION / ATTRIBUTION.md    # Atribusi Twemoji (CC-BY 4.0) & Poppins (OFL)
├── nixpacks.toml                   # Konfigurasi deploy Railway (termasuk libcairo2)
├── pytest.ini
├── README.md
├── assets/
│   ├── fonts/Poppins-Bold.ttf      # Font Poppins Bold untuk renderer kartu soal
│   └── twemoji_cache/              # Cache lokal SVG/PNG ikon (130+ ikon bawaan)
├── docs/
│   ├── acceptance_export/          # Contoh ekspor 5 soal tes penerimaan (JSON, CSV, ZIP, PNG)
│   └── screenshots/                # Tangkapan layar aplikasi & compare_models_ss.png
├── backend/
│   ├── app.py                      # Flask factory, CORS, JWT, logging, global error handlers
│   ├── config.py                   # Konfigurasi env (DB, Gemini Multi-Model, puzzles.sql, dll.)
│   ├── Procfile
│   ├── requirements.txt
│   ├── core/
│   │   ├── normalizer.py           # Normalisasi teks & slug nama berkas
│   │   ├── rebus_rules.py          # Aturan sel rebus (coret, posisi _ _ ❌, tukar ❌A=B)
│   │   ├── rebus_solver.py         # Penyusun rebus deterministik (klasik, menantang, mix ID+EN)
│   │   ├── difficulty.py           # Skor seragam per level & pembagian komposisi bab
│   │   ├── text_builder.py         # Pembangun deskripsi netral & langkah penjelasan
│   │   ├── validator.py            # Validator 7 aturan anti-duplikat & anti-bocor
│   │   ├── image_renderer.py       # Renderer kartu 980x780 PNG (warna asli, merah 4 warna, kartun)
│   │   ├── sql_importer.py         # Parser aman dump puzzles.sql
│   │   └── rate_limiter.py         # Pembatas laju /api/generate
│   ├── models/                     # users, packages, existing_questions, icons,
│   │                               # generation_jobs, drafts, settings
│   ├── routes/
│   │   ├── auth.py                 # /api/auth/login, /api/auth/me
│   │   ├── packages.py             # /api/packages (otomatis hitung next_volume)
│   │   ├── jobs.py                 # /api/generate, /api/jobs/*, approve-all, rerender, export, send-to-admin
│   │   ├── drafts.py               # /api/drafts/* (edit, regenerate, approve, reject, move, image)
│   │   ├── icons.py                # /api/icons/* (CRUD, generate kartun AI, 1-klik illustrate, /image)
│   │   ├── existing_questions.py   # /api/existing-questions/* (cari, impor CSV/SQL, sync puzzles.sql)
│   │   ├── models.py               # /api/models/* (quota, config, reset, compare, screenshot)
│   │   └── settings.py             # /api/settings
│   ├── seeds/                      # seed_db.py (auto-sync puzzles.sql) & icons_seed.py (130 ikon)
│   ├── services/
│   │   ├── generator_service.py    # Orkestrasi generate volume, regenerate, pindah soal, approve-all
│   │   ├── compare_service.py      # Eksekusi compare 2-4 model Gemini & render SS PNG
│   │   ├── llm/                    # base, gemini_client, quota_tracker, anthropic_client, mock_client, factory
│   │   └── admin/                  # FileAdminClient & HttpAdminClient
│   └── tests/                      # 51 tes otomatis pytest
└── frontend/
    ├── .env.example
    ├── vercel.json
    ├── package.json
    └── src/
        ├── app/
        │   ├── login/page.tsx      # Layar Masuk Studio Konten
        │   ├── page.tsx            # 1. Atur Ketentuan + ringkasan sisa token & puzzles.sql
        │   ├── jobs/page.tsx       # Riwayat Volume / Koleksi Soal
        │   ├── jobs/[id]/page.tsx  # 2. Periksa Draf (edit, rebus, pindah paket/vol, setujui semua, ekspor)
        │   ├── settings/page.tsx   # 3. Pengaturan, Katalog Ikon Kartun AI, Skor & Bank puzzles.sql
        │   ├── models/page.tsx     # 4. Model AI, Sisa Kuota Token & Compare + SS PNG
        │   ├── attribution/page.tsx
        │   └── api/                # Next.js proxy (/api/session/* & /api/backend/* no-store)
        ├── components/             # AppShell, GenerateForm, DraftCard, ManualRebusEditor,
        │                           # IconCatalogManager, RebusCardPreview, ValidatorBadge
        └── lib/                    # api.ts, types.ts, composition.ts, server-backend.ts
```

---

## Cara Menjalankan Lokal (Windows / Linux / macOS)

### Prasyarat
- **Python 3.11+** (teruji pada Python 3.13)
- **Node.js 20+** & `npm` (teruji pada Node v22)
- Kunci API Google Gemini (`GEMINI_API_KEY` dari Google AI Studio) — atau gunakan `LLM_PROVIDER=mock` untuk uji tanpa API key.

### 1. Backend Flask (Terminal 1 — dari folder root proyek)

```powershell
Copy-Item .env.example .env
# Edit .env: setel LLM_PROVIDER=gemini dan isi GEMINI_API_KEY=...
pip install -r backend/requirements.txt

# Inisialisasi tabel, 12 paket, 130 ikon, & sinkronisasi otomatis 1.190 soal puzzles.sql:
python -m backend.seeds.seed_db

# Jalankan server API di http://127.0.0.1:5000
python -m backend.app
```

Akun login bawaan (atur lewat `.env`): **`admin`** / **`admin123`**.

### 2. Frontend Next.js (Terminal 2 — dari folder `frontend`)

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Buka **`http://localhost:3000`** di browser.

---

## Panduan Alur Demo AI Editor (Siap Presentasi untuk Siswa SMK)

Gunakan urutan 5 langkah berikut (~10 menit) agar seluruh kemampuan AI Editor terlihat jelas:

1. **Login & Cek Dashboard (`1. Atur Ketentuan`)**
   - Masuk dengan akun `admin` / `admin123`.
   - Tunjukkan panel **Multi-Model Gemini Aktif**, **Sisa Kuota Token Hari Ini**, dan **Proteksi Anti-Duplikat `puzzles.sql` (1.190+ soal)** di sidebar maupun bagian atas form.
2. **Generate Soal Otomatis**
   - Pilih salah satu paket (mis. *Tebak Makanan dan Hewan* — `Vol.` otomatis terisi lanjutan), pilih gaya **Campuran (Klasik + Menantang)**, klik salah satu chip **Catatan AI**, lalu klik **Buat Draf Soal**.
   - Tunjukkan indikator loading real-time (timer berjalan, estimasi waktu, dan 4 tahap proses).
3. **Review, Edit, Pindah Soal & Persetujuan (`2. Periksa Draf`)**
   - Tunjukkan hasil kartu PNG `980×780` (balon `_ _ ❌` dan `❌B = H`, warna alami, tanpa pengulangan ikon, urutan `Mudah → Sedang → Sulit` bernomor `#1..#10`, total skor per Bab).
   - Coba **Ubah Rebus** / **Buat Ulang** 1 soal (tunjukkan nomor `#` tetap terkunci), coba tombol **`Pindah Paket / Vol`** pada 1 soal, lalu klik **`Setujui Semua Soal`** di footer bawah dan unduh **ZIP (JSON + PNG)**.
4. **AI Menggambar Kartun Animasi 2D (`3. Pengaturan & Ikon`)**
   - Buka tab **Katalog Ikon** → klik **`Gambar Kartun AI / Tambah Ikon`**, ketik benda khas Indonesia (mis. `becak`, `udang lucu`, atau `mangkok bakso`) → klik **`Gambar Kartun AI`** → tunjukkan pratinjau ilustrasi kartun 2D yang digambar AI dari nol.
   - Tunjukkan juga tab **`Soal Eksisting`** berisi 1.190+ bank soal `puzzles.sql` dengan pencarian cepat.
5. **Multi-Model, Sisa Token & Compare + SS (`4. Model AI & Compare`)**
   - Tunjukkan tabel urutan prioritas model Gemini & sisa token masing-masing model.
   - Pindah ke tab **Compare & SS Hasil Antar Model**, pilih 2–3 model (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.5-flash`), klik **`Bandingkan & Buat SS Perbandingan`**, lalu klik **`Unduh Screenshot (SS) PNG`**.

---

## Ringkasan REST API Utama

Seluruh endpoint selain `/api/health` dan `/api/auth/login` dilindungi JWT Bearer (`Authorization: Bearer <token>`).

| Kategori | Method & Endpoint | Fungsi |
|---|---|---|
| **Auth** | `POST /api/auth/login`, `GET /api/auth/me` | Login admin & cek sesi |
| **Paket** | `GET /api/packages` | Daftar 12 paket + deteksi otomatis `next_volume` |
| **Generate & Job** | `POST /api/generate` | Generate 1 volume (multi-bab, multi-model, anti-duplikat) |
| | `GET /api/jobs`, `GET /api/jobs/<id>` | Daftar riwayat volume & detail job beserta seluruh draf |
| | `POST /api/jobs/<id>/approve-all` | Setujui sekaligus seluruh soal valid pada 1 volume |
| | `POST /api/jobs/<id>/rerender-images` | Render ulang semua gambar (warna asli / gaya merah 4 warna) |
| | `GET /api/jobs/<id>/export?format=zip_json\|zip_csv\|json\|csv` | Ekspor soal disetujui + gambar PNG + `ATTRIBUTION.txt` |
| | `POST /api/jobs/<id>/send-to-admin` | Kirim soal disetujui ke adapter Web Admin (`file`/`http`) |
| **Draf Soal** | `PATCH /api/drafts/<id>` | Edit teks, tingkat kesulitan, atau susunan rebus manual |
| | `POST /api/drafts/<id>/regenerate` | Buat ulang 1 soal (nomor `#` & level terkunci, ikon unik) |
| | `POST /api/drafts/<id>/approve`, `/reject` | Setujui / tolak per soal |
| | `POST /api/drafts/<id>/move` | Pindah urutan (`up`/`down`), pindah Bab, atau **pindah ke Volume/Paket lain** |
| | `GET /api/drafts/<id>/image` | Ambil/unduh PNG kartu soal `980×780` |
| **Katalog Ikon** | `GET/POST /api/icons`, `PATCH/DELETE /api/icons/<id>` | Kelola katalog ikon (termasuk simpan SVG/PNG custom) |
| | `POST /api/icons/generate` | AI menggambar ilustrasi kartun animasi 2D atau cari Twemoji |
| | `POST /api/icons/<id>/illustrate` | 1-klik ubah ikon lama menjadi ilustrasi kartun animasi 2D AI |
| | `GET /api/icons/<kode_hex>/image` | Sajikan aset gambar ikon (PNG/SVG) |
| **Bank Soal** | `GET /api/existing-questions?q=&limit=` | Cari & lihat bank soal anti-duplikat (`puzzles.sql` + admin) |
| | `POST /api/existing-questions/sync-puzzles-sql` | Sinkronisasi ulang berkas `puzzles.sql` |
| | `POST /api/existing-questions/import` | Impor bank soal dari berkas `.sql` maupun `.csv` |
| **Multi-Model & Compare** | `GET /api/models/quota` | Sisa kuota token harian, status tiap model Gemini & riwayat failover |
| | `PATCH /api/models/config`, `POST /api/models/quota/reset` | Atur urutan prioritas/batas kuota harian & reset kuota |
| | `POST /api/models/compare` | Bandingkan 2–4 model Gemini pada ketentuan identik |
| | `GET /api/models/compare/<id>/screenshot` | Pratinjau & unduh Screenshot (SS) PNG perbandingan antar model |
| **Pengaturan** | `GET/PATCH /api/settings` | Skor per level, bobot kesulitan, mode netral, palet warna |

---

## Cara Menjalankan Pengujian Otomatis

1. **Backend (`pytest` — 51 tes lulus)** — dari root proyek:
   ```powershell
   python -m pytest -q
   ```
2. **Frontend Komponen (`vitest` — 15 tes lulus)** — dari root proyek:
   ```powershell
   npm --prefix frontend test
   ```
3. **Pemeriksaan Tipe TypeScript (`0 error`)**:
   ```powershell
   npx --prefix frontend tsc -p frontend/tsconfig.json --noEmit
   ```
4. **Frontend Production Build**:
   ```powershell
   npm --prefix frontend run build
   ```

---

## Variabel Environment Utama

### Backend (`.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `DATABASE_URL` | `sqlite:///main_yuk.db` | SQLite lokal atau MySQL (`mysql+pymysql://user:pass@host:3306/db?charset=utf8mb4`) |
| `JWT_SECRET_KEY` | *(wajib di produksi)* | Kunci penandatanganan JWT (minimal 32 byte) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / `admin123` | Akun admin awal yang dibuat oleh `seed_db.py` |
| `LLM_PROVIDER` | `mock` | Pilihan: `gemini` (disarankan), `anthropic`, atau `mock` |
| `GEMINI_API_KEY` | *(wajib untuk Gemini)* | API key dari Google AI Studio (disimpan hanya di `.env`, tidak di-commit) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Model Gemini utama (urutan multi-model bisa diatur dari UI `/models`) |
| `GEMINI_FALLBACK_MODELS` | *(opsional, pisah koma)* | Model cadangan tambahan selain rantai bawaan |
| `GEMINI_ILLUSTRATION_MODELS` | *(opsional, pisah koma)* | Prioritas model untuk menggambar kartun 2D AI (bawaan: `gemini-3.5-flash`) |
| `GEMINI_IMAGE_GEN_ENABLED` | `false` | Setel `true` bila akun Gemini berbayar ingin mengaktifkan raster `gemini-3.1-flash-image` |
| `PUZZLES_SQL_PATH` | `./puzzles.sql` | Lokasi berkas dump bank soal anti-duplikat |
| `AUTO_SYNC_PUZZLES_SQL` | `true` | Otomatis sinkronkan `puzzles.sql` ke database saat startup |
| `ADMIN_CLIENT` | `file` | Adapter web admin: `file` atau `http` |
| `ADMIN_API_BASE_URL` / `ADMIN_API_TOKEN` | *(kosong)* | Base URL & token untuk integrasi `HttpAdminClient` ke Web Admin live |
| `GENERATE_RATE_LIMIT_MAX` / `WINDOW_SECONDS` | `10` / `60` | Batas laju `POST /api/generate` |
| `CORS_ORIGINS` | `http://localhost:3000` | Origin frontend yang diizinkan |

### Frontend (`frontend/.env.local`)

| Variabel | Default | Keterangan |
|---|---|---|
| `BACKEND_API_URL` | `http://127.0.0.1:5000` | URL backend Flask untuk Next.js server-side proxy |
| `COOKIE_SECURE` | `false` | Setel `true` pada deployment HTTPS |

---

## Panduan Integrasi ke Web Admin Main Yuk! (Live)

Tersedia **2 jalur integrasi** yang siap dipilih saat menggabungkan generator ini ke Web Admin Main Yuk! (Laravel PHP di `mainyuk_dev`):

1. **Integrasi Langsung via Ekspor / Impor (Tanpa Ubah Kode Web Admin)**:
   - Editor menyetujui soal di `2. Periksa Draf` → unduh **`ZIP (JSON + PNG)`** atau **`ZIP (CSV + PNG)`**.
   - Setiap item JSON sudah memuat `jawaban_utama`, `varian_jawaban`, `kesulitan`, `kesulitan_skor`, `petunjuk`, `deskripsi_visual`, `penjelasan`, `rebus`, `gambar` (nama file PNG `980×780` di folder `images/`), serta `ATTRIBUTION.txt`.
2. **Integrasi API Langsung (`HttpAdminClient` / Microservice Flask)**:
   - **Opsi A (Push dari Generator ke Laravel)**: setel `ADMIN_CLIENT=http`, isi `ADMIN_API_BASE_URL` & `ADMIN_API_TOKEN` di `.env`, lalu sesuaikan pemetaan payload di [`backend/services/admin/http_client.py`](backend/services/admin/http_client.py) sesuai endpoint live Web Admin Main Yuk! (`get_packages`, `get_existing_questions`, `create_question` + unggah PNG).
   - **Opsi B (Laravel memanggil REST API Flask)**: deploy backend Flask (lihat `nixpacks.toml` & `backend/Procfile`, mendukung MySQL via `DATABASE_URL`), lalu panggil endpoint `/api/generate`, `/api/jobs/<id>`, `/api/drafts/<id>/image`, `/api/models/quota`, dan `/api/models/compare` langsung dari controller Laravel.
   - **Sinkronisasi Bank Soal Live**: arahkan `DATABASE_URL` atau jadwalkan `POST /api/existing-questions/import` (file `.sql`/`.csv`) dari tabel `puzzles` live agar soal yang baru diterbitkan di Web Admin tidak pernah terulang oleh AI Editor.

---

## Panduan Singkat Deploy

- **Backend (Railway / VPS)**: hubungkan repositori, gunakan `nixpacks.toml` (otomatis memasang `libcairo2` untuk `cairosvg`), atur `DATABASE_URL` MySQL, `JWT_SECRET_KEY`, `LLM_PROVIDER=gemini`, dan `GEMINI_API_KEY`.
- **Frontend (Vercel / VPS)**: setel Root Directory ke `frontend`, isi environment variable `BACKEND_API_URL` ke domain backend dan `COOKIE_SECURE=true`.
