# AGENTS.md

Peta kerja untuk sesi OpenCode berikutnya. Proyek: prototipe web rekomendasi game (tugas Sistem Rekomendasi), FastAPI + Jinja2 + SQLite, content-based filtering. **Jangan ubah kode kecuali diminta.** Bahasa komentar, UI, pesan error, dan dokumentasi: Indonesia.

## Struktur Direktori

- `app/` — aplikasi web utama (satu-satunya paket Python aplikasi).
  - `main.py` — semua route FastAPI, dependency auth/DB, helper `render()` & `fetch_games()`, `lifespan`, registrasi global Jinja2 `nav_tags`.
  - `recommender.py` — business logic rekomendasi: TF-IDF tags, cosine similarity, popularitas, kualitas, `Recommender`, `load_recommender()`, `get_user_data()`.
  - `database.py` — `SCHEMA` SQLite, `DB_PATH`, `get_conn()`, `init_db()`.
  - `auth.py` — hash/verifikasi password PBKDF2-SHA256 (200.000 iterasi).
  - `templates/` — Jinja2 SSR: `base.html`, `_macros.html` (macro `card`), `login/register/onboarding/home/detail/library.html`.
  - `static/` — `css/style.css`, `js/app.js` (fetch vanilla), `img/placeholder.svg`. Tanpa build step.
- `scripts/` — skrip operasional (semua menambahkan root ke `sys.path`, jalankan sebagai file dari root):
  - `prepare_data.py` — sampling dataset Kaggle `data/raw/` → `data/processed/{games,ratings}.csv`.
  - `seed_db.py` — isi ulang `games` & `seed_ratings` dari CSV ke `gamediscover.db`.
  - `evaluate.py` — Precision/Recall@10 (300 user uji, holdout 20%, seed 42, relevan rating ≥ 4), bandingkan mode `pop` vs `cb`.
  - `demo.py` — contoh cold-start & Game Serupa.
  - `smoke_ui.py` — uji end-to-end via `TestClient`; membuat lalu menghapus user acak `ui_XXXX` di DB nyata.
  - `buat_gambar.py` — regenerasi `gambar_distribusi_rating.png` & `gambar_evaluasi.png`; butuh `matplotlib` (tidak ada di `requirements.txt`).
- `data/processed/` — `games.csv` (1.994 game) & `ratings.csv` (52.293 rating), di-commit. `data/raw/` — dataset Kaggle, gitignored.
- `gamediscover.db` — SQLite lokal hasil seed, gitignored. Root juga berisi `README.md`, `requirements.txt`, gambar PNG output.

## Tech Stack

- Python 3.11; FastAPI 0.162 (Starlette), Uvicorn, Jinja2 SSR, `python-multipart`, `httpx` (TestClient), `itsdangerous`.
- Database: SQLite via modul `sqlite3` bawaan, SQL mentah tanpa ORM/migrasi. `DB_PATH = "gamediscover.db"` relatif terhadap CWD → server & skrip wajib dijalankan dari root proyek.
- ML/data: pandas, numpy, scipy, scikit-learn (`TfidfVectorizer`, `cosine_similarity`, `normalize`).
- State management: sesi login di cookie (Starlette `SessionMiddleware`, `max_age` 7 hari, `SECRET_KEY` env dengan fallback dev); model rekomendasi & cache katalog di memori `app.state` (dibangun saat startup); data persisten di SQLite.
- Frontend: Bootstrap 5 via CDN + JS vanilla `fetch`, tanpa framework/bundler.
- Tidak ada konfigurasi pytest, lint, formatter, typecheck, CI, pre-commit, `opencode.json`, atau file instruksi lain (CLAUDE.md/.cursorrules).
- Env conda lokal yang sudah berisi dependensi: `sisrekomS5` (Python 3.11, termasuk matplotlib). README menyebut env `game-discover`.

## Entry Point & Alur Eksekusi

- Entry point ASGI: `app.main:app` (`uvicorn app.main:app --reload` dari root).
- Startup (`lifespan`): `init_db()` membuat tabel jika belum ada → `load_recommender()` membaca `games`, `seed_ratings`, dan `library` yang sudah dirating (user_id library dinegasikan agar tidak bentrok) → menyimpan `app.state.rec`, `pop_order`, top-30 `genres`; `all_tags` dihitung lazy saat pertama dipakai `nav_tags`.
- Alur request: route di `app/main.py` → dependency `db()` (koneksi SQLite per request) dan `current_user` (cek session → tabel `users`; gagal → `NotAuthenticated`: POST `/library/*` balas 401 JSON, route lain 303 ke `/login`) → query SQL langsung atau panggil `recommender` (`recommend_for`, `similar_games`, `get_user_data`) → `render()` (TemplateResponse Jinja2; fallback JSON bila file template tidak ada) / `JSONResponse` / `RedirectResponse` 303.
- Alur halaman: `/register` (hash password, set session, 303 `/onboarding`) → `/onboarding` (pilih 3–5 genre valid, simpan `favorite_genres` dipisah `|`) → `/` (redirect ke onboarding bila belum punya genre & library; katalog difilter `q`/`tag`, urut `pop_order`, 24/halaman; 12 rekomendasi "Recommended for You" dari `recommend_for`) → `/game/{id}` (detail + 6 Game Serupa) → `/library` (daftar game user).
- Aksi JSON (dipanggil `app/static/js/app.js`): POST `/library/add/{id}`, POST `/library/rate/{id}` (form `rating` 1–5), POST `/library/remove/{id}`. Total 13 route method; `/docs` tersedia otomatis.
- Alur rekomendasi (`app/recommender.py`): `tags` dipisah `|` → TF-IDF → profil user dari game yang dirating (bobot `max(rating-2, 0)`) + genre onboarding (bobot 0.5 bila sudah ada rating), dinormalisasi → skor = cosine + `BETA`(0.3)×popularitas + `GAMMA`(0.05)×kualitas → game yang dimiliki/rating dikeluarkan → top-k. `mode="pop"` = baseline popularitas untuk evaluasi. Game Serupa = cosine tags murni. Bobot di konstanta atas file / fungsi `_cb_scores`.
- Alur data: Kaggle raw → `prepare_data.py` → `data/processed/*.csv` → `seed_db.py` → SQLite → `load_recommender()` saat startup → route → template/JSON.

## Konvensi & Aturan Penting

- Arsitektur monolitik sederhana: route + akses SQL di `main.py`, logika ML di `recommender.py`, tanpa layer service/repository/ORM. Tabel baru/kolom baru hanya lewat `SCHEMA` di `database.py` (dijalankan tiap startup).
- Penamaan: Python `snake_case`; template lowercase; path route berbahasa Inggris; teks UI campuran Indonesia/Inggris (`Add to Library`, `My Library`, `Recommended for You`, `Game Serupa`).
- `game_id` = `app_id` Steam/Kaggle (rename terjadi di `prepare_data.py`). `tags` dan `favorite_genres` disimpan sebagai string dipisah `|`.
- Auth: username regex `^[A-Za-z0-9_]{3,30}$`, password min 6 karakter, format hash `salt$hash`; session cookie. Untuk uji curl/Postman harus login dulu dan simpan cookie.
- Aturan library: add = `INSERT OR IGNORE`; rate hanya meng-update baris library yang ada (404 bila belum ditambahkan); remove menghapus rating sekaligus.
- Popularitas (`rec.pop`) dihitung saat startup dari `seed_ratings` + `library` yang dirating; rating baru dari web hanya mengubah profil user itu sampai server di-restart (`--reload` hanya terpicu perubahan file).
- `seed_db.py` menghapus `games` & `seed_ratings` lalu insert ulang; `users`/`library` tetap. `smoke_ui.py` & `evaluate.py` butuh DB ter-seed (1.994 game / 52.293 seed rating).
- `data/raw/` dan `*.db` gitignored; `data/processed/` di-commit. `prepare_data.py` hanya perlu bila membangun ulang data dari raw.
- Template: `render()` cek keberadaan file template; `nav_tags` didaftarkan via `templates.env.globals` di akhir `main.py`; macro `card(g, owned_ids=[], desc=False)` di `_macros.html`.
- Hook JS berupa atribut `data-add`, `data-rate`, `data-remove`, `data-game`, `data-item`; `smoke_ui.py` meng-assert `data-game`.

## Perintah

```bash
conda activate sisrekomS5        # atau buat env game-discover sesuai README
pip install -r requirements.txt

python scripts/seed_db.py        # rebuild gamediscover.db (hapus games & seed_ratings)
uvicorn app.main:app --reload    # jalankan dari root proyek

python scripts/smoke_ui.py       # verifikasi utama (e2e, butuh DB ter-seed)
python scripts/evaluate.py       # Precision/Recall@10 pop vs cb
python scripts/demo.py           # contoh cold-start & Game Serupa
python scripts/buat_gambar.py    # opsional; butuh matplotlib
```

- Tidak ada test suite pytest/lint/typecheck; `smoke_ui.py` adalah verifikasi utama.
- Jalankan skrip sebagai file (`python scripts/...`), bukan `python -m scripts...`.
- Detail metodologi data, evaluasi, dan batasan ada di `README.md`.
