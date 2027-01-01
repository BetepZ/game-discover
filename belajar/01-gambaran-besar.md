# 01 — Gambaran Besar: Peta Proyek & Satu Request dari Awal ke Akhir

**Pertanyaan inti:** *Bagian-bagian apa saja yang membentuk sistem ini, dan
bagaimana mereka tersambung dari data sampai tampil di browser?*

> Sebelum: dokumen ini yang pertama. Sesudah: [02 — Lapisan Data](02-lapisan-data.md).

---

## 1. Peta folder proyek

```
game-discover/
├── app/
│   ├── main.py               # semua route web + startup + helper
│   ├── database.py           # skema SQLite + koneksi
│   ├── auth.py               # hash password
│   ├── recommender_hybrid.py # INTI: semua logika rekomendasi
│   ├── templates/            # HTML Jinja2 (base, home, detail, onboarding, ...)
│   └── static/               # css, js, img
├── scripts/
│   ├── prepare_data.py       # dataset Kaggle → CSV
│   ├── seed_db.py            # CSV → tabel games & seed_ratings
│   ├── generate_demographics.py # buat dummy demografis
│   ├── seed_demographics.py  # CSV demografis → tabel seed_demographics
│   ├── evaluate.py           # Precision/Recall@10 5 mode
│   ├── verifikasi_hybrid.py  # uji invarian
│   ├── smoke_ui.py           # uji end-to-end
│   └── demo.py               # contoh keluaran
├── data/processed/           # games.csv, ratings.csv, demographics.csv
├── docs/                     # dokumen alur logika (PDF/HTML)
├── belajar/                  # ← dokumen yang sedang kamu baca
├── gamediscover.db           # SQLite (tidak di-commit)
├── README.md
└── requirements.txt
```

Ada **satu file yang jadi inti segalanya**: `app/recommender_hybrid.py`
(381 baris). File lain hanya menyiapkan data, memanggil, atau menampilkan.

---

## 2. Dua momen penting: "saat start" vs "per request"

Ini pembedaan yang paling sering membingungkan. Perhatikan dua momen:

| Momen | Kapan terjadi | Apa yang terjadi | Ada di |
|---|---|---|---|
| **Startup** | sekali, saat `uvicorn` dinyalakan | DB disiapkan, model rekomendasi dibangun, disimpan di `app.state.rec` | `main.py:25-38` (`lifespan`) |
| **Per request** | setiap kali halaman dibuka | data user diambil, skor dihitung pakai model yang sudah ada, HTML dirender | `main.py:201-229` (`home`) |

**Analogi:** startup itu seperti membuka warung dan **memasak semua bahan
sekaligus** (model sudah siap). Per request itu seperti **melayani satu
pembeli**: ambil pesanannya (`ur`, `demo`), hitung pakai bahan yang sudah ada,
sajikan. Model tidak dihitung ulang tiap request — hanya skor untuk user itu
yang dihitung.

> **Konsekuensi:** rating baru yang kamu berikan di web **langsung** dipakai
> untukmu (karena `ur` dibaca per request), tetapi **tidak** mengubah
> `item_sim`/SVD untuk user lain sampai server di-restart.

---

## 3. Alur satu request `GET /` (home)

Ikuti satu request dari browser ke HTML:

```
1. Browser: GET /
2. main.py:201  @app.get("/")  → fungsi home() dipanggil
3. main.py:204  ur, owned, demo = get_user_data(conn, user_id)
                 └─ recommender_hybrid.py:371  baca tabel library + user_demographics
4. main.py:205  kalau demo None dan owned kosong → redirect /onboarding
5. main.py:208  rec = request.app.state.rec        (model yang dibangun saat startup)
6. main.py:222  rec_ids = rec.recommend_for(ur, demo, owned, k=12, mode="hybrid")
                 └─ recommender_hybrid.py:314  hitung skor semua game → top-12
7. main.py:226  recommended = fetch_games(conn, rec_ids)   (ambil metadata game)
8. main.py:223  render(request, "home.html", {...})         (Jinja2)
9. Browser menampilkan "Recommended for You" (home.html:5-8)
```

Setiap langkah itu punya dokumennya sendiri: langkah 3-4 → dokumen 07, langkah
6 → dokumen 05/06/07, langkah 5 → dokumen 03, langkah 7 → dokumen 02.

---

## 4. Konsep inti: hybrid = demographic + collaborative

Sistem menggabungkan **tiga komponen**, masing-masing menghasilkan satu angka
0–1 untuk tiap game:

| Komponen | Menjawab pertanyaan | Sumber sinyal |
|---|---|---|
| **Demographic** | "Orang seperti saya biasanya suka game apa?" | atribut user: umur, gender, negara |
| **Item-based CF** | "Game ini mirip game yang saya sukai?" | pola rating bersama antar-game |
| **SVD (model-based CF)** | "Pola umum rating seperti apa yang tersembunyi?" | faktor laten matriks rating |

Lalu digabung dengan **bobot adaptif** berdasarkan banyaknya rating user:

```
0 rating   → 100% demographic          (cold start)
1–4 rating → 60% demo, 25% ib, 15% svd
≥5 rating  → 15% demo, 70% ib, 15% svd
```

Ini ada di `recommender_hybrid.py:45-60` (`W_COLD`, `W_FEW`, `W_RICH`,
`_hybrid_weights`). Dokumen 07 menjelaskan baris per baris.

> **KOREKSI umum:** "hybrid" di proyek ini adalah gabungan **demographic +
> item-based CF + SVD**. Tags game hanya dipakai untuk filter katalog, bukan
> untuk menghitung skor.

---

## 5. Peta fungsi penting → dokumen

| Fungsi / bagian | File:baris | Dokumen |
|---|---|---|
| `SCHEMA`, `get_conn`, `init_db` | `database.py:5-60` | 02 |
| `lifespan` | `main.py:25-38` | 03 |
| `load_recommender` | `recommender_hybrid.py:352-368` | 03 |
| `HybridRecommender.__init__` | `recommender_hybrid.py:64-135` | 04 |
| `_build_demographics` | `recommender_hybrid.py:140-168` | 06 |
| `_seg_scores`, `_demo_scores` | `recommender_hybrid.py:170-216` | 06 |
| `_ib_scores` | `recommender_hybrid.py:221-250` | 05 |
| `similar_games` | `recommender_hybrid.py:252-279` | 05 |
| `_svd_scores` | `recommender_hybrid.py:284-309` | 06 |
| `recommend_for` | `recommender_hybrid.py:314-349` | 07 |
| `get_user_data` | `recommender_hybrid.py:371-381` | 07 |
| route `home` (`GET /`) | `main.py:201-229` | 07 |
| route `detail` (`GET /game/{id}`) | `main.py:232-244` | 07 |
| route onboarding | `main.py:163-197` | 07 |

---

## 6. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Isi | Contoh nyata |
|---|---|---|---|
| `rec` | `HybridRecommender` | model lengkap | `app.state.rec` |
| `gids` | `ndarray` int (1994,) | daftar `game_id` | `[113020, 249050, ...]` |
| `idx` | `dict` | `game_id → posisi` | `idx[275850] = 520` |
| `uidx` | `dict` | `user_id → posisi` | `uidx[2043000] = 0` |
| `n_items` | `int` | jumlah game | `1994` |
| `n_users` | `int` | jumlah user di matriks rating | `5005` |
| `pop` | `ndarray` (1994,) | popularitas 0–1 | `pop[idx[440]] = 1.0` |
| `quality` | `ndarray` | `positive_ratio/100` | `quality[idx[275850]] = 0.76` |
| `ur` | `dict` | `{game_id: rating}` user | `{275850: 5, 49520: 4}` |
| `owned` | `set` | game milik user | `{275850, 49520, ...}` |
| `demo` | `tuple`/`None` | `(age, gender, country)` | `('18-24', 'Male', 'Indonesia')` |

---

## 7. Konsep framework yang sering membingungkan (analogi singkat)

| Konsep | Analogi | Di proyek ini |
|---|---|---|
| **Dekorator** `@app.get("/")` | "menempelkan label 'kalau ada tamu datang ke pintu /, panggil fungsi ini'" | `main.py:201` |
| **Dependency injection** `user=Depends(current_user)` | "sebelum masuk, satpam mengecek identitas dan menyerahkan kartu tamu" | `main.py:71-82` |
| **lifespan / startup** | "membuka warung pagi hari: nyalakan kompor, siapkan bahan" | `main.py:25-38` |
| **`app.state`** | "lemari gudang milik warung, isinya bisa diambil semua pelayan" | `main.py:29` `app.state.rec` |
| **`Form(...)`** | "kolom isian dari formulir HTML" | `main.py:118` |
| **`TemplateResponse`** | "mencetak nota dari data + template HTML" | `main.py:88` |

Penjelasan lebih lengkap ada di dokumen 03.

---

## 8. Kasus tepi yang relevan di gambaran besar

- **User belum punya demografis dan library kosong** → `home` redirect ke
  `/onboarding` (`main.py:205-206`).
- **User punya demografis tapi belum rating** → tetap dapat rekomendasi
  (100% demographic) — inilah cold start.
- **Rating baru** → langsung mengubah `ur` user itu, tapi model global tidak
  berubah sampai restart (lihat bagian 2).

---

## 9. Inti sarinya

1. Inti logika ada di **satu file**: `app/recommender_hybrid.py`; file lain
   hanya menyiapkan data, memanggil, atau menampilkan.
2. Ada **dua momen**: model dibangun **sekali saat startup** (`lifespan`,
   disimpan di `app.state.rec`), lalu **tiap request** hanya menghitung skor
   untuk user itu.
3. Satu request home: `home()` → `get_user_data()` → `recommend_for(...)` →
   `fetch_games()` → render `home.html`.
4. Hybrid menggabungkan **demographic + item-based CF + SVD** dengan bobot
   adaptif sesuai jumlah rating user (cold start = 100% demographic).
5. Detail game memakai `similar_games()` (item-based CF) untuk "Game Serupa".

---

## 10. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Dari mana data rekomendasi berasal?" | Tabel `seed_ratings` (rating dataset) + `library` (rating user web); demografis dari `seed_demographics` + `user_demographics`. |
| "Kenapa pakai hybrid?" | Satu metode saja tidak cukup: demographic untuk user baru (cold start), CF untuk user yang sudah punya rating; digabung dengan bobot adaptif. |
| "Kapan model dihitung?" | Sekali saat startup (`lifespan` → `load_recommender()`), disimpan di `app.state.rec`. |
| "Kalau user kasih rating baru, langsung berubah?" | Ya untuk user itu (`ur` dibaca per request). Model global (item_sim/SVD) baru berubah setelah restart. |
| "Kenapa ada `app.state`?" | Agar model yang sudah dibangun bisa dipakai semua route tanpa dibangun ulang. |
