# 02 — Lapisan Data: Skema Database & Pipeline Data

**Pertanyaan inti:** *Data apa saja yang ada di sistem, dari mana asalnya, dan
masuk ke tabel mana?*

> Sebelum: [01 — Gambaran Besar](01-gambaran-besar.md). Sesudah: [03 — Startup & State](03-startup-dan-state.md).

---

## 1. Skema 6 tabel (`app/database.py:5-49`)

Semua tabel dibuat lewat satu string `SCHEMA` dan dijalankan dengan
`CREATE TABLE IF NOT EXISTS` — artinya **aman dijalankan berulang**, tidak
menghapus data yang sudah ada.

```sql
-- database.py:6-10
CREATE TABLE IF NOT EXISTS games (
    game_id INTEGER PRIMARY KEY,
    title TEXT, tags TEXT, description TEXT,
    release_date TEXT, price REAL, positive_ratio INTEGER, image_url TEXT
);
```

```sql
-- database.py:11-17
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    favorite_genres TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

```sql
-- database.py:18-26
CREATE TABLE IF NOT EXISTS library (
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, game_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (game_id) REFERENCES games(game_id)
);
```

```sql
-- database.py:27-34
CREATE TABLE IF NOT EXISTS seed_ratings (
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    PRIMARY KEY (user_id, game_id)
);
CREATE INDEX IF NOT EXISTS idx_seed_game ON seed_ratings(game_id);
CREATE INDEX IF NOT EXISTS idx_library_user ON library(user_id);
```

```sql
-- database.py:35-48
CREATE TABLE IF NOT EXISTS seed_demographics (
    user_id INTEGER PRIMARY KEY,
    age_group TEXT NOT NULL,
    gender TEXT NOT NULL,
    country TEXT NOT NULL,
    is_dummy INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS user_demographics (
    user_id INTEGER PRIMARY KEY,
    age_group TEXT NOT NULL,
    gender TEXT NOT NULL,
    country TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);
```

### Bedah sintaks SQL

| Sintaks | Arti |
|---|---|
| `INTEGER PRIMARY KEY` | kolom kunci utama, otomatis unik. |
| `PRIMARY KEY (user_id, game_id)` | kunci gabungan: satu user hanya boleh punya satu baris per game. |
| `UNIQUE NOT NULL` | tidak boleh kosong dan tidak boleh kembar (username). |
| `CHECK (rating BETWEEN 1 AND 5)` | rating hanya boleh 1–5. |
| `FOREIGN KEY ... REFERENCES` | relasi ke tabel lain (user_id harus ada di `users`). |
| `DEFAULT CURRENT_TIMESTAMP` | otomatis diisi waktu sekarang. |
| `CREATE INDEX` | mempercepat pencarian pada kolom itu. |

---

## 2. Arti tiap tabel (fungsi dalam sistem)

| Tabel | Jumlah baris nyata | Dipakai untuk |
|---|---|---|
| `games` | 1.994 | katalog + `quality` (positive_ratio) |
| `users` | 5 | akun web (login) |
| `library` | 16 | game milik user web + ratingnya |
| `seed_ratings` | 52.293 | rating dataset → matriks rating |
| `seed_demographics` | 5.000 | demografis dummy user dataset |
| `user_demographics` | 1 | demografis user web (isian onboarding) |

> **Catatan penting:** `seed_ratings` adalah rating dari **dataset** (5.000
> user), sedangkan `library` adalah rating dari **user web** (akun yang login).
> Di `load_recommender` keduanya digabung menjadi satu matriks rating
> (dokumen 03).

---

## 3. Koneksi & inisialisasi (`app/database.py:52-60`)

```python
# database.py:52-55
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn
```

| Bagian | Penjelasan |
|---|---|
| `DB_PATH = "gamediscover.db"` (`database.py:3`) | path relatif → **server & skrip wajib dijalankan dari root proyek**. |
| `check_same_thread=False` | koneksi boleh dipakai lintas thread (FastAPI). |
| `row_factory = sqlite3.Row` | hasil query bisa diakses seperti dict (`row["title"]`), bukan tuple. |

```python
# database.py:58-60
def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
```

`with` memastikan koneksi ditutup; `executescript` menjalankan seluruh `SCHEMA`
(6 `CREATE TABLE IF NOT EXISTS`). Dipanggil di `lifespan` (`main.py:27`).

---

## 4. Pipeline data: dari CSV ke tabel

Ada dua kelompok data, dua jalur seeding:

### A. Data katalog + rating dataset

```
data/processed/games.csv ──┐
data/processed/ratings.csv ─┴─► scripts/seed_db.py ─► tabel games + seed_ratings
```

`scripts/seed_db.py` membaca CSV lalu `to_sql(..., if_exists="append")`.
Perhatian: skrip ini **menghapus** `games` & `seed_ratings` dulu (`DELETE`),
tidak menyentuh tabel lain. Dipakai hanya saat membangun ulang data.

### B. Data demografis dummy

```
scripts/generate_demographics.py ─► data/processed/demographics.csv
                                        │
scripts/seed_demographics.py ───────────┴─► tabel seed_demographics (ADITIF)
```

`generate_demographics.py` membuat data demografis untuk 5.000 user dataset:
user dikelompokkan dengan **KMeans (k=12, seed 42)** berdasarkan pola
rating-nya, lalu tiap cluster dipetakan ke satu kombinasi
`(age_group, gender, country)` yang unik. Tujuannya agar tiap segmen punya
preferensi khas. Kolom `is_dummy = 1` menandai data sintetis.

`seed_demographics.py` hanya mengisi tabel `seed_demographics` (tanpa
`DELETE`), dan berhenti jika isinya sudah sama dengan CSV.

---

## 5. Skema demografis: pilihan nilai yang valid

Nilai yang boleh dipakai didefinisikan di `recommender_hybrid.py:32-34` dan
dipakai juga untuk validasi form onboarding:

```python
# recommender_hybrid.py:32-34
AGE_GROUPS = ["13-17", "18-24", "25-34", "35-44", "45+"]
GENDERS = ["Male", "Female", "Other"]
COUNTRIES = ["Indonesia", "Malaysia", "Singapore", "US", "Japan", "Other"]
```

Contoh baris nyata di `seed_demographics`: `(0, '25-34', 'Female', 'Malaysia', 1)`.
Contoh baris nyata di `user_demographics`: `(17, '18-24', 'Male', 'Indonesia')`
(akun `demo_hybrid`).

---

## 6. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Isi | Contoh |
|---|---|---|---|
| `DB_PATH` | `str` | nama file SQLite | `"gamediscover.db"` |
| `SCHEMA` | `str` | semua DDL 6 tabel | — |
| `conn` | `sqlite3.Connection` | koneksi ke DB | — |
| `row` | `sqlite3.Row` | satu baris hasil query | `row["title"]` |
| `games` | DataFrame | 1.994 baris | `game_id, title, tags, positive_ratio` |
| `seed` | DataFrame | 52.293 baris | `user_id, game_id, rating` |
| `lib` | DataFrame | hanya `library` yang dirating | 16 baris (termasuk 6 milik demo) |
| `seed_demo` | DataFrame | 5.000 baris | `user_id, age_group, gender, country` |
| `user_demo` | DataFrame | 1 baris (demo) | `17, 18-24, Male, Indonesia` |

---

## 7. Kasus tepi di lapisan data

- **Tabel belum ada** → `CREATE TABLE IF NOT EXISTS` di `SCHEMA` membuatnya
  otomatis saat `init_db()`.
- **`library` tanpa rating** (game baru ditambahkan, belum diberi bintang) →
  `load_recommender` hanya mengambil `WHERE rating IS NOT NULL`
  (`recommender_hybrid.py:360`), sehingga rating kosong tidak ikut ke matriks.
- **`game_id` di rating tidak ada di katalog** → disaring di
  `HybridRecommender.__init__` (`recommender_hybrid.py:75`).
- **`favorite_genres` di tabel `users`** → masih ada kolomnya, tetapi tidak
  dipakai untuk rekomendasi (sisa versi lama).

> **KOREKSI umum:** tabel `seed_ratings` dan `library` **bukan** tabel yang
> sama. `seed_ratings` = rating dataset (5.000 user, 52.293 baris);
> `library` = interaksi user web. Keduanya baru digabung di `load_recommender`.

---

## 8. Inti sarinya

1. Ada **6 tabel**: `games`, `users`, `library`, `seed_ratings`,
   `seed_demographics`, `user_demographics`.
2. `seed_ratings` (rating dataset) dan `library` (rating user web) adalah dua
   sumber rating yang nanti **digabung** saat model dibangun.
3. Data demografis user dataset adalah **dummy sintetis** (KMeans → segmen),
   bukan atribut nyata; user web mengisi demografisnya sendiri di onboarding.
4. Semua tabel dibuat dengan `CREATE TABLE IF NOT EXISTS` → aman dijalankan
   berulang, tidak menghapus data.
5. `init_db()` dipanggil saat startup (`lifespan`), sebelum model dibangun.

---

## 9. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kenapa ada tabel `seed_*` dan tabel biasa?" | `seed_*` = data dataset (5.000 user); tabel biasa = akun web. `library` adalah interaksi user web. |
| "Dari mana data demografis?" | Dataset asli tidak punya; dibuat dummy dengan KMeans (k=12) lalu dipetakan ke segmen. User web mengisi sendiri lewat onboarding. |
| "Kenapa `library` punya `PRIMARY KEY (user_id, game_id)`?" | Satu user hanya bisa punya satu baris per game — mencegah duplikat. |
| "Apa bedanya `seed_demographics` dan `user_demographics`?" | `seed_demographics` untuk 5.000 user dataset (dummy); `user_demographics` untuk akun web (isian form). |
| "Kalau `seed_db.py` dijalankan, data hilang?" | Hanya `games` dan `seed_ratings` yang dihapus lalu diisi ulang; tabel lain tidak disentuh. |
