# AGENTS.md

Peta kerja untuk sesi OpenCode berikutnya. Proyek: prototipe web rekomendasi game (tugas Sistem Rekomendasi), FastAPI + Jinja2 + SQLite, **hybrid: demographic filtering + collaborative filtering** (item-based CF + model-based SVD). Kode content-based lama **disimpan** (tidak dihapus) di `app/recommender.py` dan salinannya di `backup_cb/` sebagai referensi. **Jangan ubah kode kecuali diminta.** Bahasa komentar, UI, pesan error, dan dokumentasi: Indonesia.

## Aturan Wajib (dari pemilik proyek)

- **Database tidak boleh menghapus data lama** tanpa izin. Tambah tabel/kolom boleh (`CREATE TABLE IF NOT EXISTS` di `SCHEMA`). `scripts/seed_db.py` (berisi DELETE games/seed_ratings) hanya dijalankan bila memang membangun ulang tabel lama dan sudah disetujui; untuk data demografis pakai `scripts/seed_demographics.py` (aditif).
- **Semua terkait content-based tidak dihapus, hanya di-backup** (`backup_cb/` + `app/recommender.py` + branch git `main`).
- VCS: branch kerja `fitur/rekomendasi-hybrid`; `gamediscover.db` gitignored sehingga dicadangkan manual (`gamediscover.db.bak`).
- Env conda: `sisrekomS5` (jangan buat venv baru).

## Struktur Direktori

- `app/` — aplikasi web utama (satu-satunya paket Python aplikasi).
  - `main.py` — semua route FastAPI, dependency auth/DB, helper `render()` & `fetch_games()`, `lifespan`, registrasi global Jinja2 `nav_tags`; onboarding demografis (`user_demographics`).
  - `recommender_hybrid.py` — **logika rekomendasi aktif**: Demographic, Item-based CF (cosine co-occurrence biner + shrinkage), SVD (`svds` residual), Hybrid berbobot adaptif; `HybridRecommender`, `load_recommender()`, `get_user_data()` (mengembalikan `ur, owned, demo`).
  - `recommender.py` — kode content-based lama, **tidak dipakai aplikasi**, dipertahankan sebagai referensi.
  - `database.py` — `SCHEMA` SQLite (6 tabel: games, users, library, seed_ratings, seed_demographics, user_demographics), `DB_PATH`, `get_conn()`, `init_db()`.
  - `auth.py` — hash/verifikasi password PBKDF2-SHA256 (200.000 iterasi).
  - `templates/` — Jinja2 SSR: `base.html`, `_macros.html` (macro `card`), `login/register/onboarding/home/detail/library.html`. Onboarding kini form demografis (umur, gender, negara).
  - `static/` — `css/style.css`, `js/app.js` (fetch vanilla), `img/placeholder.svg`. Tanpa build step.
- `scripts/` — skrip operasional (semua menambahkan root ke `sys.path`, jalankan sebagai file dari root):
  - `prepare_data.py` — sampling dataset Kaggle `data/raw/` → `data/processed/{games,ratings}.csv`.
  - `seed_db.py` — isi ulang `games` & `seed_ratings` dari CSV ke `gamediscover.db` (berisi DELETE; tidak menyentuh tabel demografis).
  - `generate_demographics.py` — generator dummy demografis (KMeans k=12 atas pola rating, seed 42) → `data/processed/demographics.csv`.
  - `seed_demographics.py` — isi tabel `seed_demographics` dari CSV secara aditif (sinkron = skip; `--replace` hanya untuk tabel itu).
  - `evaluate.py` — Precision/Recall@10 5 mode (`pop`, `demo`, `ib`, `svd`, `hybrid`); 300 user uji, holdout 20%, seed 42, relevan ≥ 4, demographic leave-one-out.
  - `demo.py` — contoh cold-start demographic & Game Serupa item-based CF.
  - `verifikasi_hybrid.py` — uji invarian: semua mode, owned dikeluarkan, cold-start, fallback popularitas, similar_games, DB tidak berubah, backup CB utuh.
  - `smoke_ui.py` — uji end-to-end via `TestClient`; membuat lalu menghapus user acak `ui_XXXX` di DB nyata.
  - `buat_gambar.py` — regenerasi `gambar_distribusi_rating.png` & `gambar_evaluasi.png` (grafik 5 mode); butuh `matplotlib`.
- `backup_cb/` — salinan kode CB sebelum migrasi (main.py, recommender.py, template, skrip).
- `data/processed/` — `games.csv` (1.994 game), `ratings.csv` (52.293 rating), `demographics.csv` (5.000 user dummy), di-commit. `data/raw/` gitignored.
- `gamediscover.db` — SQLite lokal hasil seed, gitignored. Root juga berisi `README.md`, `requirements.txt`, gambar PNG, `gamediscover.db.bak` (cadangan manual).

## Tech Stack

- Python 3.11; FastAPI 0.162 (Starlette), Uvicorn, Jinja2 SSR, `python-multipart`, `httpx` (TestClient), `itsdangerous`.
- Database: SQLite via modul `sqlite3` bawaan, SQL mentah tanpa ORM/migrasi. `DB_PATH = "gamediscover.db"` relatif terhadap CWD → server & skrip wajib dijalankan dari root proyek.
- ML/data: pandas, numpy, scipy (`csr_matrix`, `svds`), scikit-learn (`KMeans`, `normalize`).
- State management: sesi login di cookie (Starlette `SessionMiddleware`, `max_age` 7 hari, `SECRET_KEY` env dengan fallback dev); model rekomendasi & cache katalog di memori `app.state` (dibangun saat startup); data persisten di SQLite.
- Frontend: Bootstrap 5 via CDN + JS vanilla `fetch`, tanpa framework/bundler.
- Tidak ada konfigurasi pytest, lint, formatter, typecheck, CI, pre-commit, `opencode.json`, atau file instruksi lain (CLAUDE.md/.cursorrules).
- Env conda lokal yang sudah berisi dependensi: `sisrekomS5` (Python 3.11, termasuk matplotlib). README menyebut env `sisrekomS5`.

## Entry Point & Alur Eksekusi

- Entry point ASGI: `app.main:app` (`uvicorn app.main:app --reload` dari root).
- Startup (`lifespan`): `init_db()` membuat tabel jika belum ada → `load_recommender()` (dari `recommender_hybrid`) membaca `games`, `seed_ratings`, `library` yang sudah dirating (user_id library dinegasikan agar tidak bentrok), `seed_demographics`, `user_demographics`; membangun model demographic + item-based CF + SVD → menyimpan `app.state.rec`, `pop_order`, top-30 `genres`; `all_tags` dihitung lazy saat pertama dipakai `nav_tags`.
- Alur request: route di `app/main.py` → dependency `db()` (koneksi SQLite per request) dan `current_user` (cek session → tabel `users`; gagal → `NotAuthenticated`: POST `/library/*` balas 401 JSON, route lain 303 ke `/login`) → query SQL langsung atau panggil `recommender_hybrid` (`recommend_for`, `similar_games`, `get_user_data`) → `render()` (TemplateResponse Jinja2; fallback JSON bila file template tidak ada) / `JSONResponse` / `RedirectResponse` 303.
- Alur halaman: `/register` (hash password, set session, 303 `/onboarding`) → `/onboarding` (form demografis: age_group, gender, country → `INSERT ... ON CONFLICT DO UPDATE` ke `user_demographics`) → `/` (redirect ke onboarding bila belum punya demografis & library; katalog difilter `q`/`tag`, urut `pop_order`, 24/halaman; 12 rekomendasi "Recommended for You" dari `recommend_for(..., mode="hybrid")`) → `/game/{id}` (detail + 6 Game Serupa via `similar_games` item-based CF) → `/library` (daftar game user).
- Aksi JSON (dipanggil `app/static/js/app.js`): POST `/library/add/{id}`, POST `/library/rate/{id}` (form `rating` 1–5), POST `/library/remove/{id}`. Total 13 route method; `/docs` tersedia otomatis.
- Alur rekomendasi (`app/recommender_hybrid.py`):
  - Demographic: bobot positif `max(rating-2, 0)` per segmen (age 0.5, gender 0.25, country 0.25), normalisasi tiap segmen, gabung berbobot (dinormalisasi atas atribut yang tersedia), fallback popularitas bila tanpa demografis.
  - Item-based CF: matriks biner user×item → co-occurrence `co` → cosine biner × shrinkage `co/(co+IB_SHRINK=10)`; skor = jumlah berbobot `max(rating-2,0)` similarity item yang dirating; juga untuk `similar_games`.
  - SVD: `svds` pada matriks residual (rating − mean user), `SVD_FACTORS=16`.
  - Hybrid: `w_demo×demo + w_ib×ib + w_svd×svd + GAMMA×kualitas`; bobot adaptif `_hybrid_weights(n_rating)`: 0 → (1,0,0), 1–4 → (0.6,0.25,0.15), ≥5 → (0.15,0.70,0.15). `BETA=0.05`, `GAMMA=0.02`. Mode `pop|demo|ib|svd|hybrid`.
  - `recommend_for(ur, demo, owned=None, uid=None, k=12, mode="hybrid")`; `uid` hanya untuk user dataset (web user jangan kirim `uid`).
- Alur data: Kaggle raw → `prepare_data.py` → `data/processed/*.csv` → `seed_db.py` (tabel lama) + `generate_demographics.py`/`seed_demographics.py` (tabel demografis) → SQLite → `load_recommender()` saat startup → route → template/JSON.

## Konvensi & Aturan Penting

- Arsitektur monolitik sederhana: route + akses SQL di `main.py`, logika ML di `recommender_hybrid.py`, tanpa layer service/repository/ORM. Tabel baru/kolom baru hanya lewat `SCHEMA` di `database.py` (dijalankan tiap startup).
- Penamaan: Python `snake_case`; template lowercase; path route berbahasa Inggris; teks UI campuran Indonesia/Inggris (`Add to Library`, `My Library`, `Recommended for You`, `Game Serupa`).
- `game_id` = `app_id` Steam/Kaggle (rename terjadi di `prepare_data.py`). `tags` dan `favorite_genres` disimpan sebagai string dipisah `|`; `tags` hanya untuk filter katalog/navbar/badge (bukan skor). `favorite_genres` masih ada di tabel `users` tetapi tidak dipakai rekomendasi.
- Data demografis: user dataset = dummy sintetis (`seed_demographics`, `is_dummy=1`, KMeans cluster→segmen); user web = isian onboarding (`user_demographics`).
- Auth: username regex `^[A-Za-z0-9_]{3,30}$`, password min 6 karakter, format hash `salt$hash`; session cookie. Untuk uji curl/Postman harus login dulu dan simpan cookie.
- Aturan library: add = `INSERT OR IGNORE`; rate hanya meng-update baris library yang ada (404 bila belum ditambahkan); remove menghapus rating sekaligus.
- Model (`item_sim`, SVD, popularitas) dibangun saat startup dari `seed_ratings` + `library` yang dirating; rating baru dari web mengubah `ur`/profil user itu langsung di request, tetapi model global baru berubah setelah server di-restart.
- `seed_db.py` menghapus `games` & `seed_ratings` lalu insert ulang; tabel lain tetap. `smoke_ui.py`, `evaluate.py`, `verifikasi_hybrid.py` butuh DB ter-seed (1.994 game / 52.293 seed rating / 5.000 seed demographics).
- `data/raw/` dan `*.db` (termasuk `*.db.bak`) gitignored; `data/processed/` di-commit. `prepare_data.py` hanya perlu bila membangun ulang data dari raw.
- Template: `render()` cek keberadaan file template; `nav_tags` didaftarkan via `templates.env.globals` di akhir `main.py`; macro `card(g, owned_ids=[], desc=False)` di `_macros.html`.
- Hook JS berupa atribut `data-add`, `data-rate`, `data-remove`, `data-game`, `data-item`; `smoke_ui.py` meng-assert `data-game`.

## Perintah

```bash
conda activate sisrekomS5        # jangan buat venv baru
pip install -r requirements.txt

python scripts/seed_db.py                # rebuild tabel games & seed_ratings (berisi DELETE; hati-hati)
python scripts/generate_demographics.py  # bila demographics.csv belum ada
python scripts/seed_demographics.py      # seed aditif tabel seed_demographics
uvicorn app.main:app --reload            # jalankan dari root proyek

python scripts/smoke_ui.py               # verifikasi utama (e2e, butuh DB ter-seed)
python scripts/verifikasi_hybrid.py      # uji invarian recommender hybrid
python scripts/evaluate.py               # Precision/Recall@10 5 mode
python scripts/demo.py                   # contoh cold-start & Game Serupa
python scripts/buat_gambar.py            # opsional; butuh matplotlib
```

- Tidak ada test suite pytest/lint/typecheck; `smoke_ui.py` + `verifikasi_hybrid.py` adalah verifikasi utama.
- Jalankan skrip sebagai file (`python scripts/...`), bukan `python -m scripts...`.
- Detail metodologi data, evaluasi, dan batasan ada di `README.md`.
