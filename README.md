# Game Discover

Prototipe website rekomendasi game digital (mirip Steam) untuk tugas mata kuliah **Sistem Rekomendasi**.
Sistem memakai pendekatan **Hybrid: Demographic Filtering + Collaborative Filtering** (Item-based CF dan Model-based SVD), dilengkapi bobot popularitas dan kualitas. Logika rekomendasi lama berbasis Content-Based Filtering tidak dihapus; tersimpan di `app/recommender.py` dan salinannya di `backup_cb/` sebagai referensi.

## Fitur

| Halaman | Fungsi |
|---|---|
| Register / Login | Akun dengan username dan password (session cookie, password di-hash PBKDF2) |
| Onboarding | Mengisi profil demografis (kelompok umur, gender, negara) untuk mengatasi cold-start |
| Home | "Recommended for You", katalog game, pencarian judul dan filter genre di navbar, pagination |
| Detail Game | Info game, tombol "Add to Library", daftar "Game Serupa" (item-based CF) |
| My Library | Game yang dimiliki, rating bintang 1-5, hapus dari library |

## Tech Stack

| Lapisan | Teknologi |
|---|---|
| Bahasa | Python 3.11 |
| Web server | Uvicorn (ASGI) |
| Framework | FastAPI (di atas Starlette) |
| Template | Jinja2 (server-side rendering) |
| Database | SQLite (modul bawaan `sqlite3`, SQL langsung tanpa ORM) |
| Data dan ML | Pandas, NumPy, SciPy, scikit-learn |
| Frontend | HTML, Bootstrap 5 (CDN), JavaScript vanilla (`fetch`) |
| Pengujian | TestClient (httpx), skrip evaluasi |

Daftar paket dan versinya ada di `requirements.txt`.

## Cara Kerja Sistem Rekomendasi

Sistem memakai pendekatan **Hybrid** yang menggabungkan tiga komponen. Semua logika ada di `app/recommender_hybrid.py`:

### 1. Demographic Filtering
Atribut user: `age_group` (13-17, 18-24, 25-34, 35-44, 45+), `gender` (Male, Female, Other), `country` (Indonesia, Malaysia, Singapore, US, Japan, Other).

- Untuk setiap segmen (umur, gender, negara) dihitung jumlah bobot rating positif `max(rating - 2, 0)` per game dari data rating.
- Karakter user: untuk segmen umur (bobot 0.5) + gender (0.25) + negara (0.25), skor tiap segmen dinormalisasi 0-1 lalu digabung berbobot.
- Bila suatu atribut tidak tersedia/kosong, bobotnya dinormalisasi atas atribut yang tersedia (fallback bertingkat).
- User tanpa data demografis sama sekali → fallback ke popularitas global.

Data demografis untuk 5.000 user dataset adalah **dummy sintetis** (`data/processed/demographics.csv`, `is_dummy=1`) yang dibuat dengan KMeans atas pola rating user (`scripts/generate_demographics.py`, seed 42), lalu tiap cluster dipetakan ke satu kombinasi atribut. Tujuannya agar tiap segmen punya preferensi yang khas (bukan data nyata).

### 2. Item-based Collaborative Filtering
- Matriks biner user x item (1 bila user merating item) → matriks co-occurrence `co[i,j]` = jumlah user yang merating item i dan j.
- Similarity item-item = cosine co-occurrence `co[i,j] / sqrt(|i| * |j|)`, dikalikan shrinkage keyakinan `co[i,j] / (co[i,j] + 10)` (item dengan sedikit co-rating diredam).
- Skor rekomendasi user = jumlah (berbobot `max(rating-2, 0)`) similarity item yang sudah dirating user terhadap semua item, dinormalisasi 0-1.
- **Game Serupa** = top-k similarity item-item (fallback popularitas bila item belum punya rating).

### 3. Model-based Collaborative Filtering (SVD)
- Matriks residual sparse (rating − mean user) difaktorisasi dengan `scipy.sparse.linalg.svds` (16 faktor laten).

### 4. Hybrid (gabungan berbobot adaptif)
```
skor = w_demo x skor_demo + w_ib x skor_item_cf + w_svd x skor_svd + GAMMA x kualitas
```
| Jumlah rating user | Bobot (demo, item-based, svd) |
|---|---|
| 0 (cold start) | 1.00, 0.00, 0.00 — 100% demographic |
| 1-4 | 0.60, 0.25, 0.15 — demographic dominan |
| >= 5 | 0.15, 0.70, 0.15 — CF dominan |

Game yang sudah ada di library dikeluarkan, lalu 12 skor tertinggi ditampilkan sebagai "Recommended for You".

### Bobot dan konstanta
Dapat diubah di bagian atas `app/recommender_hybrid.py`:

| Konstanta | Nilai | Arti |
|---|---|---|
| `W_AGE`, `W_GENDER`, `W_COUNTRY` | 0.5, 0.25, 0.25 | Bobot atribut demographic |
| `IB_SHRINK` | 10.0 | Shrinkage keyakinan co-occurrence item-based |
| `SVD_FACTORS` | 16 | Jumlah latent factor SVD |
| `W_COLD`, `W_FEW`, `W_RICH` | lihat tabel | Bobot hybrid adaptif per jumlah rating |
| `BETA` | 0.05 | Bobot popularitas (tie-breaker mode ib/svd) |
| `GAMMA` | 0.02 | Bobot kualitas (persentase ulasan positif) |

## Dataset

Sumber: Kaggle **"Game Recommendations on Steam"** (antonkozyriev). Disampling menjadi:

| Item | Jumlah |
|---|---|
| Game | 1.994 |
| User | 5.000 |
| Rating | 52.293 |

Tahapan (`scripts/prepare_data.py`):
1. Membaca `recommendations.csv` secara bertahap (chunk), memilih 2.000 game dengan ulasan terbanyak.
2. Mengambil subset user (`user_id % 200 == 0`), menyaring user dengan minimal 5 interaksi, lalu sampel 5.000 user (seed 42).
3. Mengonversi perilaku menjadi rating 1-5 (aturan di bawah).
4. Menggabungkan metadata (deskripsi dan tags) serta membuat URL gambar sampul dari CDN Steam.

Dataset tidak memiliki rating eksplisit maupun kolom genre, sehingga:

| Direkomendasikan | Jam main | Rating |
|---|---|---|
| Ya | < 2 | 3 |
| Ya | 2 sampai < 20 | 4 |
| Ya | >= 20 | 5 |
| Tidak | < 2 | 1 |
| Tidak | >= 2 | 2 |

Ambang 2 dan 20 jam adalah asumsi. Kolom `tags` dipakai untuk filter katalog/navbar/badge, bukan untuk skor rekomendasi. Rating dataset (`seed_ratings`) dipakai sebagai data collaborative filtering dan menghitung popularitas.

### Data Demografis Dummy
Dataset tidak punya atribut demografis. `scripts/generate_demographics.py` membuat `data/processed/demographics.csv` (5.000 user) secara deterministik: user dikelompokkan dengan KMeans (k=12, seed 42) pada matriks rating yang di-mean-center, lalu tiap cluster dipetakan ke satu kombinasi `(age_group, gender, country)` yang unik. Kolom `is_dummy=1` menandai data ini sintetis. `scripts/seed_demographics.py` mengisi tabel `seed_demographics` secara aditif (tanpa menyentuh tabel lama).

## Struktur Proyek

```
game-discover/
├── app/
│   ├── __init__.py
│   ├── main.py            # rute FastAPI, session, katalog
│   ├── auth.py            # hash dan verifikasi password
│   ├── database.py        # skema SQLite dan koneksi
│   ├── recommender_hybrid.py  # rekomendasi hybrid (demographic + CF)
│   ├── recommender.py     # kode content-based lama (disimpan sebagai referensi)
│   ├── templates/         # base, _macros, login, register, onboarding, home, detail, library
│   └── static/            # css/style.css, js/app.js, img/placeholder.svg
├── backup_cb/             # salinan kode content-based sebelum migrasi
├── scripts/
│   ├── prepare_data.py    # sampling dan konversi dataset
│   ├── seed_db.py         # memasukkan CSV ke SQLite (tabel lama)
│   ├── generate_demographics.py  # generator dummy demografis
│   ├── seed_demographics.py      # seed aditif tabel seed_demographics
│   ├── evaluate.py        # evaluasi Precision@10 dan Recall@10 (5 mode)
│   ├── demo.py            # contoh keluaran rekomendasi
│   ├── verifikasi_hybrid.py      # uji invarian recommender hybrid
│   └── smoke_ui.py        # uji end-to-end halaman web
├── data/
│   ├── raw/               # dataset Kaggle (tidak di-commit)
│   └── processed/         # games.csv, ratings.csv, demographics.csv
├── requirements.txt
└── README.md
```

## Skema Database (SQLite)

| Tabel | Kolom utama | Isi |
|---|---|---|
| `games` | game_id, title, tags, description, release_date, price, positive_ratio, image_url | Metadata game |
| `users` | user_id, username, password_hash, favorite_genres, created_at | Akun web |
| `library` | user_id, game_id, rating (1-5, boleh kosong), added_at | Game milik user dan rating-nya |
| `seed_ratings` | user_id, game_id, rating | Rating dari dataset |
| `seed_demographics` | user_id, age_group, gender, country, is_dummy | Demografis dummy user dataset (sintetis) |
| `user_demographics` | user_id, age_group, gender, country | Demografis user web (isian onboarding) |

## Endpoint

| Method | Path | Respons | Login |
|---|---|---|---|
| GET, POST | `/register` | HTML / redirect | Tidak |
| GET, POST | `/login` | HTML / redirect | Tidak |
| GET | `/logout` | Redirect | Tidak |
| GET, POST | `/onboarding` | HTML / redirect | Ya |
| GET | `/` | HTML (Home; parameter `q`, `tag`, `page`) | Ya |
| GET | `/game/{game_id}` | HTML (Detail) | Ya |
| GET | `/library` | HTML (My Library) | Ya |
| POST | `/library/add/{game_id}` | JSON | Ya |
| POST | `/library/rate/{game_id}` | JSON (form: `rating` 1-5) | Ya |
| POST | `/library/remove/{game_id}` | JSON | Ya |

Total 13 endpoint, tiga di antaranya JSON. Dokumentasi interaktif otomatis tersedia di `/docs`. Autentikasi memakai session cookie, sehingga pengujian dari luar browser (curl, Postman) harus login lebih dulu dan menyimpan cookie.

## Cara Menjalankan

```bash
conda activate sisrekomS5        # atau buat env sesuai kebutuhan
pip install -r requirements.txt

# Data hasil olahan sudah ada di data/processed/.
# Isi tabel lama (games, seed_ratings) -- PERHATIAN: skrip ini menghapus & mengisi ulang
# tabel games & seed_ratings saja (tabel users/library/seed_demographics tidak disentuh).
python scripts/seed_db.py

# Isi tabel demografis secara ADITIF (tidak menghapus tabel lama):
python scripts/generate_demographics.py   # bila demographics.csv belum ada
python scripts/seed_demographics.py

# Jalankan server (dari root proyek)
uvicorn app.main:app --reload
```

Buka http://127.0.0.1:8000. Alur pemakaian: Register, isi profil demografis, Home, buka game, Add to Library, beri rating di My Library, lalu lihat rekomendasi di Home berubah ke mode hybrid.

Bila `data/processed/` tidak ada, bangun ulang dari dataset Kaggle:
```bash
mkdir -p data/raw      # letakkan games.csv, games_metadata.json, recommendations.csv di sini
python scripts/prepare_data.py
python scripts/seed_db.py
python scripts/generate_demographics.py
python scripts/seed_demographics.py
```

Jalankan semua perintah dari root proyek.

## Pengujian

```bash
python scripts/evaluate.py           # evaluasi 5 mode (pop, demo, ib, svd, hybrid)
python scripts/smoke_ui.py           # uji end-to-end seluruh halaman dan rute
python scripts/verifikasi_hybrid.py  # uji invarian rekomender hybrid + DB
python scripts/demo.py               # contoh rekomendasi cold-start dan Game Serupa
```

## Hasil Evaluasi

Skema: 300 user uji (minimal 10 rating), 20% rating setiap user disembunyikan, model dibangun tanpa rating tersebut. Statistik demografis dihitung dari data train dan kontribusi user uji dikurangi (leave-one-out) agar tidak bocor. Item relevan adalah rating tersembunyi >= 4, dengan K = 10. Bobot hybrid dipilih lewat split validasi terpisah (bukan data uji).

| Metode | Precision@10 | Recall@10 |
|---|---|---|
| Popularitas (baseline) | 0.0169 | 0.0608 |
| Demographic | 0.0248 | 0.0960 |
| Item-based CF | 0.0345 | 0.1280 |
| Model-based SVD | 0.0107 | 0.0474 |
| **Hybrid** | **0.0366** | **0.1410** |

Hybrid memberi hasil terbaik. Item-based CF menjadi kontributor terkuat; demographic membantu terutama untuk cold-start. **Catatan:** data demografis adalah dummy sintetis yang sengaja dikorelasikan dengan cluster selera, sehingga hasil evaluasi `demo`/`hybrid` menunjukkan bahwa alur metode bekerja, bukan klaim akurasi demografis dunia nyata.

## Keterbatasan

- Rating dataset jarang (sekitar 10 rating per user) dan diturunkan dari jam main dan rekomendasi, bukan rating eksplisit.
- Data demografis 5.000 user bersifat dummy sintetis (KMeans cluster → segmen), bukan atribut nyata.
- Model (similarity item & SVD) dibangun saat server menyala, sehingga rating baru dari web baru memengaruhinya setelah server di-restart. Profil dan rekomendasi user itu sendiri langsung berubah.
- SVD pada data yang sangat sparse (kepadatan ~0,5%) memberi kontribusi kecil; denormalisasi mean-per-user dan 16 faktor dipilih dari uji cepat.
- Bobot hybrid dipilih lewat validasi satu split (seed 42), belum tuning sistematis.
- Prototipe: `SECRET_KEY` bawaan hanya untuk pengembangan. Atur variabel lingkungan `SECRET_KEY` untuk penggunaan nyata.

## Pengembangan Lanjutan

- Tuning bobot hybrid dengan validasi silang (k-fold) agar lebih stabil.
- Mengganti data demografis dummy dengan atribut nyata bila tersedia.
- Diversifikasi hasil rekomendasi.
- Memperbarui model/popularitas secara berkala tanpa restart.

## Kredit

Dataset: *Game Recommendations on Steam* (Kaggle, antonkozyriev). Gambar sampul dimuat dari CDN Steam.