# Generator Soal Main Yuk! (AI Editor Studio)

Alat bantu internal **AI Editor** untuk membuat, memvalidasi, merender gambar kartu soal (`980×780` PNG), menggambar ilustrasi kartun animasi 2D AI (siap ekspor PNG transparan `1024×1024`), membandingkan antar model Gemini, menyunting, dan mengekspor soal **100% siap impor** ke **Studio Konten / Web Admin Main Yuk!** (`mainyuk_dev`).

Antarmuka dan alur kerja diselaraskan langsung dengan **Main Yuk! Studio Konten Live** (4 jenis konten, 6 kategori resmi *Main Langsung*, format *Impor soal*, aturan batch *Soal dari gambar*, dan *Pustaka ilustrasi*).

---

## Ringkasan Fitur Utama

### 1. 4 Jenis Target Konten Main Yuk! Live & Gaya Tebak Gambar Menantang
- **4 Mode Target Konten Resmi CMS Live** di layar **`1. Generate Soal`** (`/`):
  1. **Soal Solo (Paket / Volume)** *(bawaan)*: standar **2 Bab × 10 soal = 20 soal**, terpisah per 12 seri paket resmi (10 Indonesia `id`, 1 English `en`, 1 Minangkabau `min`) dengan **deteksi otomatis lanjutan nomor Volume (`Vol. N`)**.
  2. **Soal Main Langsung**: dilengkapi pilihan **6 kategori resmi CMS Live** — `Tebak Kota` (`cities`), `Tebak Makanan` (`foods`), `Tebak Benda` (`objects`), `Tebak Ungkapan` (`expressions`), `Campuran` (`blend`), dan `Minang` (`culture`).
  3. **Liga Mingguan**: otomatis menyesuaikan struktur **5 soal per edisi** (1 Bab, komposisi proporsional lintas level).
  4. **Soal Arena (Duel 1v1 & Arena Grup)**: otomatis menghasilkan `stable_key` berformat **`cms_arena/...`** sesuai skema Arena CMS Live.
- **Metadata Hak Gambar & Lisensi Batch (CMS Live)**: panel pengaturan `jenis_lisensi` (`original_inatechno`, `cc_by_4`, `public_domain`, `licensed_external`), `pemilik`, `sumber`, `url_bukti_lisensi`, dan `atribusi` yang ikut tersimpan pada setiap job dan masuk ke JSON ekspor.
- **3 Mode Gaya Soal Rebus**:
  - **Campuran (Klasik + Menantang)** *(bawaan)*: memadukan variasi sel 2×2 klasik dan gaya menantang ala *Tebak Gambar* secara bergantian.
  - **Menantang (Tebak Gambar)**: memprioritaskan 3 ikon penuh, balon komik coret posisi (`_ _ ❌KU`, `❌U _ _ _ _`), dan balon tukar huruf langsung (`❌B = H`) tanpa tanda pemisah `+`.
  - **Klasik (2×2 Standar)**: ikon + balon coretan diagonal standar + sel huruf.
- **Mode Campuran Bahasa (`ID + EN`)**: menggabungkan minimal 1 ikon berbahasa Inggris dan 1 ikon berbahasa Indonesia dalam 1 soal rebus dengan jawaban Bahasa Indonesia.
- **Tanpa Pengulangan Ikon**: penyusun rebus (`rebus_solver.py`) melarang pengulangan `kode_hex` ikon di seluruh 20 soal dalam satu volume (termasuk saat *Buat Ulang* 1 soal).
- **Tema Soal Opsional & Preset Prompt Catatan AI**: field tema opsional (otomatis mengikuti nama paket/kategori bila kosong) + 6 chip preset prompt siap klik.
- **Tampilan Loading Ber-Timer**: menampilkan timer live (`00:01`), estimasi waktu, progress bar, dan 4 tahap proses saat generate berjalan.

### 2. Navigasi Khusus & Koleksi Hasil Generate per Jenis Konten
- **Sidebar Kiri Terpisah Jadi 2 Bagian Jelas** (mengikuti pola Studio Konten Main Yuk! Live):
  - **RUANG KERJA**: `1. Generate Soal` (`/`), `2. Pengaturan & Ikon` (`/settings`), `3. Model AI & Compare` (`/models`).
  - **HASIL GENERATE (KOLEKSI)**: pintu masuk terpisah beserta badge jumlah batch aktif untuk **`Semua Hasil`** (`/jobs`), **`Soal Solo (Volume)`** (`/jobs?jenis=paket_volume`), **`Main Langsung`** (`/jobs?jenis=main_langsung`), **`Liga Mingguan`** (`/jobs?jenis=liga_mingguan`), dan **`Soal Arena`** (`/jobs?jenis=soal_arena`).
- **Halaman Koleksi Terkelompok & Mudah Dicari (`/jobs`)**:
  - Tab 4 jenis konten + `Semua Hasil` dengan penghitung real-time.
  - Tab **Soal Solo** otomatis mengelompokkan hasil per **Seri Paket → Vol. 1, Vol. 2, Vol. 3** (dapat di-toggle).
  - Tab **Main Langsung** menampilkan sub-filter **6 kategori resmi** lengkap dengan jumlah batch masing-masing.
  - Pencarian cepat (judul tema, nama paket, nomor volume, `#id`), filter **Bahasa** (`ID / EN / MIN`), filter **Seri Paket**, progres persetujuan (`Disetujui X / Y`), dan tanggal pembuatan.
  - Tombol kembali di halaman detail draf (`/jobs/[id]`) otomatis mengarah kembali ke koleksi jenis soal yang sesuai.

### 3. Ekspor 100% Siap Impor ke CMS Live (`Impor soal` & `Soal dari gambar`)
- **Tombol 1-Klik `Salin JSON CMS` & Unduh `CMS JSON`** di footer halaman review draf (`/jobs/[id]`):
  - Menghasilkan payload JSON skema `mainyuk_cms_import_v1` lengkap (`judul`, `slug`, `import_key`, `language`, `content_type`, `category_slug`, `license`, `puzzles[]` dengan `stable_key`/`cms_arena/...`, `difficulty: easy|medium|hard`, `primary_answer`, `accepted_answers`, `clue`, `hint`, `explanation`, `publication_status: "draft"`, `asset_filename`, `asset_sha256`, `rebus`) yang bisa langsung ditempel/diunggah ke menu **`Impor soal`** CMS Live.
- **Ekspor `ZIP (JSON + PNG)` & `ZIP (CSV + PNG)` Siap Batch `Soal dari gambar`**:
  - Otomatis menyertakan `soal_disetujui.json`/`.csv`, **`cms_import_ready.json`**, dan `ATTRIBUTION.txt`.
  - Seluruh gambar kartu soal PNG (`980×780`) dipisah rapi per bab ke folder `images/bab_1/`, `images/bab_2/` — dan otomatis dipecah menjadi `images/bab_N_batch_2/` bila lebih dari 10 PNG agar 100% mematuhi aturan **maksimal 10 gambar per batch** di halaman **`Soal dari gambar`** CMS Live.

### 4. Multi-Model Gemini Auto-Failover & Monitor Sisa Kuota Token
- **Rantai Multi-Model Gemini Otomatis**: mendukung urutan banyak model (`gemini-3.1-flash-lite` → `gemini-3.5-flash-lite` → `gemini-2.5-flash-lite` → `gemini-3.5-flash` → `gemini-3.6-flash` → `gemini-flash-lite-latest`, plus tambah model custom).
- **Auto-Failover Tanpa Henti**: jika model utama kehabisan kuota harian atau mengembalikan HTTP `429` (`RESOURCE_EXHAUSTED`) / `503` / `404`, sistem otomatis menandai model tersebut **Kuota Habis (Auto-Skip)**, mencatat riwayat failover, dan langsung melanjutkan ke model Gemini berikutnya di seluruh fitur editor AI (Generate Volume, Buat Ulang Soal, Gambar Kartun AI, dan Compare).
- **Informasi Sisa Token Real-Time**: tampil di **Sidebar kiri**, halaman **`1. Generate Soal`**, dan halaman **`3. Model AI & Compare`** — menampilkan model aktif saat ini, total token terpakai (`input` + `output`), **sisa kuota token & persentase (%)**, jumlah panggilan hari ini, serta kontrol ubah prioritas/batas kuota/reset harian.

### 5. Compare & Screenshot (SS) Hasil Antar Model Gemini
- Halaman **`3. Model AI & Compare`** (`/models`) memungkinkan editor memilih **2–4 model Gemini sekaligus** pada paket, tema, bahasa, dan bank soal `puzzles.sql` yang identik.
- Menampilkan perbandingan side-by-side: **waktu respon**, **token terpakai**, **sisa kuota token**, **jumlah lolos validasi**, **jumlah duplikat bank soal (`0`)**, dan **pratinjau gambar kartu soal PNG**.
- Otomatis merender **Screenshot (SS) PNG side-by-side** yang dapat dilihat langsung dan diunduh 1 klik (`Unduh Screenshot (SS) PNG`).

![Perbandingan 3 Model Gemini Side-by-Side](docs/screenshots/compare_models_ss.png)

### 6. Proteksi Anti-Duplikat Bank Soal `puzzles.sql` (1.190+ Soal)
- File dump bank soal [`puzzles.sql`](puzzles.sql) otomatis diparse (`backend/core/sql_importer.py`) dan disinkronkan ke tabel `existing_questions` saat startup (`AUTO_SYNC_PUZZLES_SQL=true`) — mengekstrak **1.190 jawaban unik** (`primary_answer` + `accepted_answers`).
- Seluruh alur generate (**Generate Volume**, **Buat Ulang 1 Soal**, dan **Compare Antar Model**) memblokir keras setiap kandidat yang jawabannya (setelah normalisasi tanpa spasi/tanda baca/kapitalisasi) sudah ada di `puzzles.sql` atau draf lain.
- Di menu **`2. Pengaturan & Ikon` → `Soal Eksisting`**, tersedia pencarian bank soal, tombol 1-klik **`Sinkronkan puzzles.sql`**, serta impor berkas **`.sql` maupun `.csv`**.

### 7. AI Menggambar Ilustrasi Kartun 2D & Sinkronisasi `Pustaka Ilustrasi` (PNG 1024px + SHA-256)
- Di menu **`2. Pengaturan & Ikon` → `Katalog Ikon`**, AI dapat **menggambar sendiri ilustrasi kartun animasi 2D** (berlapis gradasi, *cel-shading*, kilap *highlight*, bayangan bawah lembut, garis tepi kartun `#2B1B17`, latar transparan) dengan pratinjau langsung di atas kanvas `#FDE5C9` dan tombol **Gambar Ulang Variasi**.
- **Siap Unggah ke `Pustaka Ilustrasi` CMS Live**:
  - Tombol **`PNG`** di setiap baris tabel katalog mengekspor ikon menjadi **PNG transparan RGBA `1024×1024` (`< 2 MiB`)** lengkap dengan header **`X-Asset-Sha256`**.
  - Setiap ikon menyimpan metadata **Lisensi & Provenance** (`jenis_lisensi`, `pemilik`, `sumber`, `url_bukti_lisensi`, `atribusi`, `prompt_sumber`) serta menampilkan badge lisensi dan cuplikan hash **`SHA-256`** otomatis.
- Tersedia tombol 1-klik **`Kartun AI`** di setiap baris tabel katalog untuk mengubah ikon Twemoji lama menjadi ilustrasi kartun 2D, modal **Edit & Simpan** di tengah layar, cari Twemoji standar, serta unggah file `.svg` / `.png` custom.
- **Pewarnaan Ikon Fleksibel**: mode bawaan **Warna Asli Objek** (sesuai warna alami benda/kartun) dengan opsi alih cepat ke **Gaya Merah 4 Warna** pada halaman review maupun pengaturan.

### 8. Alur Review, Skor Seragam, Pindah Soal & Persetujuan Massal
- **Validator Deterministik 7 Aturan (Kode, bukan AI)**: verifikasi gabungan sel rebus = jawaban persis, batas huruf & jumlah kata, deteksi duplikat `puzzles.sql`, anti-kebocoran petunjuk & deskripsi visual netral, validasi varian, kuota ikon polos, dan batas ikon `ambigu`.
- **Skor Seragam per Level & Penomoran Terkunci**:
  - Bawaan: `Mudah = 5`, `Sedang = 7`, `Sulit = 10` (1 Bab 10 soal: `4 Mudah + 4 Sedang + 2 Sulit = 68 poin`; 1 Volume 2 Bab = `136 poin`), dapat diubah di Pengaturan.
  - Saat generate awal, soal diurutkan `Mudah → Sedang → Sulit` bernomor `#1..#10` per Bab. Saat diedit atau dibuat ulang, **nomor `#` terkunci** agar urutan tidak acak.
- **Fitur Pindah Soal Lengkap**:
  - Pindah urutan naik/turun (`↑`/`↓`) dalam 1 Bab.
  - Pindah antar Bab dalam Volume yang sama.
  - Tombol **`Pindah Paket / Vol`** pada tiap-tiap kartu soal untuk memindahkan soal yang salah kategori ke **Volume yang sudah ada** maupun **Volume baru di Jenis Paket lain** (gambar, nomor `#`, dan validasi kedua volume otomatis diperbarui).
- **Tombol `Setujui Semua Soal`** di footer paling bawah halaman review draf (`/jobs/[id]`) untuk menyetujui seluruh soal valid sekaligus **tanpa menghilangkan tombol `Setujui` dan `Tolak`** di masing-masing kartu soal.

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
│   ├── models/                     # users, packages, existing_questions, icons (+lisensi_meta),
│   │                               # generation_jobs (+jenis_konten, kategori_slug, lisensi_meta),
│   │                               # drafts, settings
│   ├── routes/
│   │   ├── auth.py                 # /api/auth/login, /api/auth/me
│   │   ├── packages.py             # /api/packages (otomatis hitung next_volume)
│   │   ├── jobs.py                 # /api/content-modes, /api/generate, /api/jobs (filter & counts),
│   │   │                           # cms-import-json, approve-all, rerender, export, send-to-admin
│   │   ├── drafts.py               # /api/drafts/* (edit, regenerate, approve, reject, move, image)
│   │   ├── icons.py                # /api/icons/* (CRUD, kartun AI, illustrate, /export-png 1024px + SHA-256)
│   │   ├── existing_questions.py   # /api/existing-questions/* (cari, impor CSV/SQL, sync puzzles.sql)
│   │   ├── models.py               # /api/models/* (quota, config, reset, compare, screenshot)
│   │   └── settings.py             # /api/settings
│   ├── seeds/                      # seed_db.py (auto-migrasi kolom & auto-sync puzzles.sql) & icons_seed.py
│   ├── services/
│   │   ├── generator_service.py    # Orkestrasi 4 mode konten, CMS Live JSON, ZIP per-bab 10 PNG, approve-all
│   │   ├── compare_service.py      # Eksekusi compare 2-4 model Gemini & render SS PNG
│   │   ├── llm/                    # base, gemini_client, quota_tracker, anthropic_client, mock_client, factory
│   │   └── admin/                  # FileAdminClient & HttpAdminClient
│   └── tests/                      # 53 tes otomatis pytest (termasuk test_cms_live_alignment.py)
└── frontend/
    ├── .env.example
    ├── vercel.json
    ├── package.json
    └── src/
        ├── app/
        │   ├── login/page.tsx      # Layar Masuk Studio Konten
        │   ├── page.tsx            # 1. Generate Soal (4 target konten, 6 kategori, lisensi, sisa token)
        │   ├── jobs/page.tsx       # Koleksi Hasil Generate (tab 4 jenis, kelompok per seri/kategori, filter)
        │   ├── jobs/[id]/page.tsx  # Periksa Draf (edit, rebus, pindah paket/vol, setujui semua, Salin JSON CMS, ZIP)
        │   ├── settings/page.tsx   # 2. Pengaturan, Katalog Ikon Kartun AI (PNG 1024px & lisensi), Bank puzzles.sql
        │   ├── models/page.tsx     # 3. Model AI, Sisa Kuota Token & Compare + SS PNG
        │   ├── attribution/page.tsx
        │   └── api/                # Next.js proxy (/api/session/* & /api/backend/* no-store)
        ├── components/             # AppShell (2-bagian sidebar), GenerateForm, DraftCard, ManualRebusEditor,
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

## Panduan Alur Demo AI Editor (Siap Presentasi untuk Siswa SMK & Tim Admin)

Gunakan urutan 6 langkah berikut (~10–12 menit) agar seluruh kemampuan AI Editor & kesesuaiannya dengan CMS Main Yuk! Live terlihat jelas:

1. **Login & Cek Dashboard (`1. Generate Soal`)**
   - Masuk dengan akun `admin` / `admin123`.
   - Tunjukkan panel **Multi-Model Gemini Aktif**, **Sisa Kuota Token Hari Ini**, **Proteksi Anti-Duplikat `puzzles.sql` (1.190+ soal)**, serta **Sidebar Kiri** yang sudah dipisah menjadi **RUANG KERJA** dan **HASIL GENERATE** (Soal Solo, Main Langsung, Liga Mingguan, Soal Arena).
2. **Generate 4 Jenis Target Konten Main Yuk! Live**
   - Tunjukkan pilihan **4 Target Konten** (*Soal Solo 20 soal*, *Main Langsung 6 kategori*, *Liga Mingguan 5 soal*, *Soal Arena*) + panel **Hak Gambar & Lisensi CMS Live**.
   - Pilih salah satu mode (mis. *Soal Solo — Tebak Makanan dan Hewan* dengan nomor `Vol.` otomatis lanjut, atau *Liga Mingguan 5 soal*), pilih gaya **Campuran Menantang**, klik chip **Catatan AI**, lalu klik **Generate Soal**.
   - Tunjukkan indikator loading real-time (timer berjalan, estimasi waktu, dan 4 tahap proses).
3. **Navigasi Koleksi Hasil Generate per Jenis (`/jobs`)**
   - Klik menu **Soal Solo (Volume)**, **Main Langsung**, **Liga Mingguan**, atau **Soal Arena** di sidebar kiri.
   - Tunjukkan bahwa hasil generate tidak tercampur — sudah terkelompok rapi per **Seri Paket → Vol. 1, Vol. 2** atau **6 Kategori Main Langsung**, lengkap dengan progres persetujuan, pencarian, dan filter bahasa.
4. **Review, Pindah Soal, Setujui Semua & Ekspor CMS Live (`/jobs/[id]`)**
   - Tunjukkan hasil kartu PNG `980×780` (balon `_ _ ❌` dan `❌B = H`, warna alami, tanpa pengulangan ikon, urutan `Mudah → Sedang → Sulit` bernomor `#1..#10`, total skor per Bab).
   - Coba **Ubah Rebus** / **Buat Ulang** 1 soal (nomor `#` tetap terkunci), coba tombol **`Pindah Paket / Vol`**, lalu klik **`Setujui Semua Soal`** di footer bawah.
   - Klik **`Salin JSON CMS`** (siap tempel ke menu *Impor soal* CMS Live) dan unduh **`ZIP (JSON + PNG)`** (berisi `cms_import_ready.json` + folder `images/bab_1/`, `images/bab_2/` maks 10 PNG/batch untuk *Soal dari gambar*).
5. **AI Menggambar Kartun 2D & Ekspor `Pustaka Ilustrasi` (`2. Pengaturan & Ikon`)**
   - Buka tab **Katalog Ikon** → klik **`Gambar Kartun AI / Tambah Ikon`**, ketik benda khas Indonesia (mis. `becak`, `udang lucu`, atau `mangkok bakso`) → klik **`Gambar Kartun AI`** → tunjukkan pratinjau kartun 2D + metadata **Lisensi & Provenance** yang terisi otomatis.
   - Klik tombol **`PNG`** pada baris ikon untuk mengunduh **PNG transparan `1024×1024` (`< 2 MiB`)** beserta hash **`SHA-256`** yang siap diunggah ke *Pustaka Ilustrasi* CMS Live.
   - Tunjukkan tab **`Soal Eksisting`** berisi 1.190+ bank soal `puzzles.sql` dengan pencarian cepat.
6. **Multi-Model, Sisa Token & Compare + SS (`3. Model AI & Compare`)**
   - Tunjukkan tabel urutan prioritas model Gemini & sisa token masing-masing model.
   - Pindah ke tab **Compare & SS Hasil Antar Model**, pilih 2–3 model (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.5-flash`), klik **`Bandingkan & Buat SS Perbandingan`**, lalu klik **`Unduh Screenshot (SS) PNG`**.

---

## Ringkasan REST API Utama

Seluruh endpoint selain `/api/health` dan `/api/auth/login` dilindungi JWT Bearer (`Authorization: Bearer <token>`).

| Kategori | Method & Endpoint | Fungsi |
|---|---|---|
| **Auth** | `POST /api/auth/login`, `GET /api/auth/me` | Login admin & cek sesi |
| **Paket & Mode** | `GET /api/packages` | Daftar 12 paket + deteksi otomatis `next_volume` |
| | `GET /api/content-modes` | Daftar 4 target konten CMS Live & 6 kategori resmi *Main Langsung* |
| **Generate & Job** | `POST /api/generate` | Generate soal (4 mode konten, multi-bab, lisensi, multi-model, anti-duplikat) |
| | `GET /api/jobs?jenis_konten=&kategori_slug=&bahasa=&paket_id=` | Daftar koleksi hasil generate + `counts_by_jenis` & `jumlah_disetujui` |
| | `GET /api/jobs/<id>` | Detail job beserta seluruh draf & ringkasan komposisi per bab |
| | `POST /api/jobs/<id>/approve-all` | Setujui sekaligus seluruh soal valid pada 1 volume/batch |
| | `POST /api/jobs/<id>/rerender-images` | Render ulang semua gambar (warna asli / gaya merah 4 warna) |
| | `GET /api/jobs/<id>/cms-import-json` | Payload JSON 100% siap tempel ke menu *Impor soal* CMS Live |
| | `GET /api/jobs/<id>/export?format=cms_json\|zip_json\|zip_csv\|json\|csv` | Ekspor CMS JSON, ZIP (`cms_import_ready.json` + PNG per bab maks 10/batch), JSON, atau CSV |
| | `POST /api/jobs/<id>/send-to-admin` | Kirim soal disetujui ke adapter Web Admin (`file`/`http`) |
| **Draf Soal** | `PATCH /api/drafts/<id>` | Edit teks, tingkat kesulitan, atau susunan rebus manual |
| | `POST /api/drafts/<id>/regenerate` | Buat ulang 1 soal (nomor `#` & level terkunci, ikon unik) |
| | `POST /api/drafts/<id>/approve`, `/reject` | Setujui / tolak per soal |
| | `POST /api/drafts/<id>/move` | Pindah urutan (`up`/`down`), pindah Bab, atau **pindah ke Volume/Paket lain** |
| | `GET /api/drafts/<id>/image` | Ambil/unduh PNG kartu soal `980×780` |
| **Katalog Ikon** | `GET/POST /api/icons`, `PATCH/DELETE /api/icons/<id>` | Kelola katalog ikon (SVG/PNG custom, `lisensi_meta`, dan `sha256`) |
| | `POST /api/icons/generate` | AI menggambar ilustrasi kartun animasi 2D atau cari Twemoji + auto-isi provenance |
| | `POST /api/icons/<id>/illustrate` | 1-klik ubah ikon lama menjadi ilustrasi kartun animasi 2D AI |
| | `GET /api/icons/<kode_hex>/image` | Sajikan aset gambar ikon (PNG/SVG) |
| | `GET /api/icons/<kode_hex>/export-png?size=1024` | Ekspor PNG transparan RGBA `1024×1024` (`< 2 MiB`) + header `X-Asset-Sha256` untuk *Pustaka Ilustrasi* |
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

1. **Backend (`pytest` — 53 tes lulus)** — dari root proyek:
   ```powershell
   python -m pytest -q
   ```
2. **Frontend Komponen (`vitest` — 16 tes lulus)** — dari root proyek:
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

Tersedia **3 jalur langsung** yang siap dipakai saat menggabungkan AI Editor Studio ke Web Admin Main Yuk! (`mainyuk_dev`):

1. **Impor Langsung ke Menu `Impor soal` & `Soal dari gambar` (Tanpa Ubah Kode CMS Live)**:
   - **Teks & metadata massal (`Impor soal`)**: klik **`Salin JSON CMS`** atau unduh **`CMS JSON`** di footer review draf, lalu tempel/unggah langsung ke menu `Impor soal` CMS Live (otomatis masuk sebagai `draft` dengan `judul`, `slug`, `import_key`, `stable_key`/`cms_arena/...`, dan `license`).
   - **Gambar batch (`Soal dari gambar`)**: unduh **`ZIP (JSON + PNG)`** — gambar PNG sudah terpisah per bab di `images/bab_1/`, `images/bab_2/` dengan maksimal 10 gambar/batch sesuai batas unggah CMS Live.
   - **Aset ilustrasi (`Pustaka ilustrasi`)**: unduh PNG transparan `1024×1024` (`< 2 MiB`) via tombol **`PNG`** di Katalog Ikon beserta catatan lisensi, provenance prompt, dan `SHA-256`.
2. **Integrasi Push API (`HttpAdminClient`)**:
   - Setel `ADMIN_CLIENT=http`, isi `ADMIN_API_BASE_URL` & `ADMIN_API_TOKEN` di `.env`, lalu sesuaikan pemetaan payload di [`backend/services/admin/http_client.py`](backend/services/admin/http_client.py) sesuai endpoint live Web Admin Main Yuk! (`get_packages`, `get_existing_questions`, `create_question` + unggah PNG).
3. **Integrasi Microservice REST API Flask**:
   - Deploy backend Flask (lihat `nixpacks.toml` & `backend/Procfile`, mendukung MySQL via `DATABASE_URL`), lalu panggil endpoint `/api/generate`, `/api/jobs/<id>/cms-import-json`, `/api/drafts/<id>/image`, `/api/icons/<kode_hex>/export-png`, `/api/models/quota`, dan `/api/models/compare` langsung dari Web Admin live.
   - **Sinkronisasi Bank Soal Live**: jadwalkan `POST /api/existing-questions/import` (file `.sql`/`.csv`) dari tabel `puzzles` live agar soal yang baru diterbitkan di Web Admin tidak pernah terulang oleh AI Editor.

---

## Panduan Singkat Deploy

- **Backend (Railway / VPS)**: hubungkan repositori, gunakan `nixpacks.toml` (otomatis memasang `libcairo2` untuk `cairosvg`), atur `DATABASE_URL` MySQL, `JWT_SECRET_KEY`, `LLM_PROVIDER=gemini`, dan `GEMINI_API_KEY`.
- **Frontend (Vercel / VPS)**: setel Root Directory ke `frontend`, isi environment variable `BACKEND_API_URL` ke domain backend dan `COOKIE_SECURE=true`.
