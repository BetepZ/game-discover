# Game Discover

Prototipe website rekomendasi game digital (mirip Steam) untuk tugas mata kuliah **Sistem Rekomendasi**.
Sistem memakai pendekatan **Content-Based Filtering** (TF-IDF + Cosine Similarity) yang dilengkapi bobot popularitas dan kualitas.

## Fitur

| Halaman | Fungsi |
|---|---|
| Register / Login | Akun dengan username dan password (session cookie, password di-hash PBKDF2) |
| Onboarding | Memilih 3-5 genre favorit sebagai profil awal (mengatasi cold-start) |
| Home | "Recommended for You", katalog game, pencarian judul dan filter genre di navbar, pagination |
| Detail Game | Info game, tombol "Add to Library", daftar "Game Serupa" |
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

### 1. Representasi game (TF-IDF)
Tags setiap game (misalnya `Action|RPG|Indie`) diubah menjadi vektor dengan `TfidfVectorizer`. Satu tag dihitung sebagai satu token (pemisah `|`). Tag yang langka mendapat bobot lebih besar daripada tag yang umum. Hasilnya matriks `X` berukuran (jumlah game x jumlah tag) dengan baris berpanjang 1.

### 2. Profil user
Profil adalah vektor di ruang tag yang sama, dibentuk dari dua sumber:

| Sumber | Perlakuan |
|---|---|
| Game yang dirating | Dijumlahkan dengan bobot `max(rating - 2, 0)`: rating 1-2 bernilai 0, rating 3, 4, 5 bernilai 1, 2, 3 |
| Genre favorit (onboarding) | Bila belum ada rating: profil = vektor genre. Bila sudah ada rating: `profil + 0.5 x genre` |

Profil selalu dinormalisasi (panjang 1).

### 3. Kemiripan (Cosine Similarity)
Skor kemiripan profil user terhadap setiap game dihitung dengan cosine similarity (0 sampai 1).

### 4. Skor akhir
```
skor = cosine(profil, game) + 0.3 x popularitas + 0.05 x kualitas
```

| Komponen | Definisi | Fungsi |
|---|---|---|
| Popularitas | `ln(1 + jumlah rating >= 4)` dibagi nilai maksimum (0-1) | Membedakan game yang kemiripannya sama |
| Kualitas | Persentase ulasan positif / 100 | Pemecah seri (bobot sangat kecil) |

Game yang sudah ada di library dikeluarkan, lalu 12 skor tertinggi ditampilkan sebagai "Recommended for You".

### 5. Game Serupa
Cosine similarity antar vektor tags (kemiripan isi murni, tanpa popularitas).

### Bobot dan konstanta
Dapat diubah di bagian atas `app/recommender.py`:

| Konstanta | Nilai | Arti |
|---|---|---|
| `BETA` | 0.3 | Bobot popularitas |
| `GAMMA` | 0.05 | Bobot kualitas |

Bobot genre 0.5 dan bobot rating (`rating - 2`) berada di fungsi `_cb_scores`. Semua bobot dipilih secara heuristik dan belum dituning secara sistematis. Untuk content-based murni, set `BETA = 0` dan `GAMMA = 0`.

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

Ambang 2 dan 20 jam adalah asumsi. Kolom `tags` dipakai sebagai pengganti genre. Pada versi content-based, rating dataset (`seed_ratings`) hanya dipakai untuk menghitung popularitas.

## Struktur Proyek

```
game-discover/
├── app/
│   ├── __init__.py
│   ├── main.py            # rute FastAPI, session, katalog
│   ├── auth.py            # hash dan verifikasi password
│   ├── database.py        # skema SQLite dan koneksi
│   ├── recommender.py     # logika rekomendasi content-based
│   ├── templates/         # base, _macros, login, register, onboarding, home, detail, library
│   └── static/            # css/style.css, js/app.js, img/placeholder.svg
├── scripts/
│   ├── prepare_data.py    # sampling dan konversi dataset
│   ├── seed_db.py         # memasukkan CSV ke SQLite
│   ├── evaluate.py        # evaluasi Precision@10 dan Recall@10
│   ├── demo.py            # contoh keluaran rekomendasi
│   └── smoke_ui.py        # uji end-to-end halaman web
├── data/
│   ├── raw/               # dataset Kaggle (tidak di-commit)
│   └── processed/         # games.csv, ratings.csv
├── requirements.txt
└── README.md
```

## Skema Database (SQLite)

| Tabel | Kolom utama | Isi |
|---|---|---|
| `games` | game_id, title, tags, description, release_date, price, positive_ratio, image_url | Metadata game |
| `users` | user_id, username, password_hash, favorite_genres, created_at | Akun web |
| `library` | user_id, game_id, rating (1-5, boleh kosong), added_at | Game milik user dan rating-nya |
| `seed_ratings` | user_id, game_id, rating | Rating dari dataset (untuk popularitas) |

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
conda create -n game-discover python=3.11 -y
conda activate game-discover
pip install -r requirements.txt

# Data hasil olahan sudah ada di data/processed/. Langsung isi database:
python scripts/seed_db.py

# Jalankan server (dari root proyek)
uvicorn app.main:app --reload
```

Buka http://127.0.0.1:8000. Alur pemakaian: Register, pilih genre, Home, buka game, Add to Library, beri rating di My Library, lalu lihat rekomendasi di Home berubah.

Bila `data/processed/` tidak ada, bangun ulang dari dataset Kaggle:
```bash
mkdir -p data/raw      # letakkan games.csv, games_metadata.json, recommendations.csv di sini
python scripts/prepare_data.py
python scripts/seed_db.py
```

Jalankan semua perintah dari root proyek.

## Pengujian

```bash
python scripts/evaluate.py    # evaluasi model
python scripts/smoke_ui.py    # uji end-to-end seluruh halaman dan rute
python scripts/demo.py        # contoh rekomendasi cold-start dan Game Serupa
```

## Hasil Evaluasi

Skema: 300 user uji (minimal 10 rating), 20% rating setiap user disembunyikan, model dibangun tanpa rating tersebut. Item relevan adalah rating tersembunyi >= 4, dengan K = 10.

| Metode | Precision@10 | Recall@10 |
|---|---|---|
| Popularitas (baseline) | 0.0159 | 0.0562 |
| Content-based (+ popularitas dan kualitas) | 0.0138 | 0.0537 |

Content-based sedikit di bawah baseline popularitas pada metrik ini. Metrik hanya mengukur kecocokan dengan rating yang disembunyikan, bukan relevansi isi rekomendasi. Contoh Game Serupa menunjukkan hasil yang masuk akal (Counter-Strike mengarah ke Counter-Strike: Condition Zero dan Counter-Strike: Source).

## Keterbatasan

- Rating dataset jarang (sekitar 10 rating per user) dan diturunkan dari jam main dan rekomendasi, bukan rating eksplisit.
- Tags dipakai sebaggaai pengganti genre resmi.
- Popularitas dihitung saat server menyala, sehingga rating baru dari web baru memengaruhinya setelah server di-restart. Profil dan rekomendasi user itu sendiri langsung berubah.
- Hasil cenderung mirip dengan game yang baru dirating (kurang beragam), sifat umum content-based.
- Bobot (0.5, 0.3, 0.05) bersifat heuristik.
- Prototipe: `SECRET_KEY` bawaan hanya untuk pengembangan. Atur variabel lingkungan `SECRET_KEY` untuk penggunaan nyata.

## Pengembangan Lanjutan

- Menambahkan collaborative filtering dan model hybrid.
- Tuning bobot dengan data validasi terpisah.
- Diversifikasi hasil rekomendasi.
- Memperbarui popularitas secara berkala tanpa restart.

## Kredit

Dataset: *Game Recommendations on Steam* (Kaggle, antonkozyriev). Gambar sampul dimuat dari CDN Steam.