# Dokumen Belajar: Game Discover

Dokumen belajar ini menjelaskan **cara kerja sistem rekomendasi Game Discover**
dari nol sampai bisa kamu jelaskan ke orang lain (presentasi / ujian).

Fokusnya adalah **logika dan baris kode**, bukan kualitas data. Setiap
penjelasan merujuk ke `path:baris` yang bisa kamu buka langsung di editor.
Semua angka contoh diambil dari data proyek yang sebenarnya.

## Cara pakai

Baca berurutan dari 01 sampai 10. Setiap dokumen berdiri sendiri (bisa dibaca
terpisah), tetapi urutannya mengikuti alur eksekusi nyata proyek:

```
data → database → startup (model dibangun) → hitung skor → route → tampilan
```

Setiap dokumen punya bagian yang sama:
- **Pertanyaan inti** — yang dijawab dokumen itu.
- **Penjelasan bertahap** dengan `path:baris` + potongan kode.
- **Bedah sintaks** (numpy / pandas / FastAPI) yang dipakai.
- **Tabel arti variabel** + **contoh angka nyata**.
- **Kasus tepi**, **Inti sarinya**, dan **Kemungkinan pertanyaan dosen**.

## Daftar dokumen

| No | File | Isi |
|---|---|---|
| 01 | [01-gambaran-besar.md](01-gambaran-besar.md) | Peta proyek, alur satu request dari awal ke akhir, konsep inti hybrid. |
| 02 | [02-lapisan-data.md](02-lapisan-data.md) | Skema 6 tabel SQLite, dari mana data berasal, pipeline seeding. |
| 03 | [03-startup-dan-state.md](03-startup-dan-state.md) | `lifespan`, `load_recommender()`, `app.state`, variabel lokal vs atribut objek. |
| 04 | [04-representasi-data.md](04-representasi-data.md) | `HybridRecommender.__init__`: indeks, popularitas, residual, SVD, item similarity. Bedah numpy. |
| 05 | [05-item-based-cf.md](05-item-based-cf.md) | Co-occurrence, cosine biner, shrinkage, `_ib_scores`, `similar_games`. |
| 06 | [06-svd-dan-demographic.md](06-svd-dan-demographic.md) | `_svd_scores` (faktor laten) dan `_build_demographics` / `_demo_scores`. |
| 07 | [07-hybrid-dan-route.md](07-hybrid-dan-route.md) | `_hybrid_weights`, `recommend_for` baris per baris, route home & detail. |
| 08 | [08-kasus-tepi.md](08-kasus-tepi.md) | Cold start, fallback popularitas, data kosong, error 404/400/401. |
| 09 | [09-evaluasi-dan-keterbatasan.md](09-evaluasi-dan-keterbatasan.md) | Protokol evaluasi, Precision/Recall@10, skrip verifikasi, keterbatasan. |
| 10 | [10-glosarium-dan-rumus.md](10-glosarium-dan-rumus.md) | Semua variabel penting + semua rumus dalam satu halaman. |

## Peta alur menyeluruh

```
                      ┌──────────────────────────────┐
                      │  data/processed/*.csv         │
                      │  games, ratings, demographics │
                      └──────────────┬───────────────┘
                                     │ scripts/seed_db.py
                                     │ scripts/seed_demographics.py
                                     ▼
                      ┌──────────────────────────────┐
                      │  SQLite gamediscover.db       │
                      │  games, users, library,       │
                      │  seed_ratings, seed_demographics,
                      │  user_demographics            │
                      └──────────────┬───────────────┘
                                     │ saat server start (lifespan)
                                     ▼
              ┌──────────────────────────────────────────┐
              │ load_recommender() → HybridRecommender    │
              │  • pop (popularitas)                      │
              │  • R (matriks residual sparse)            │
              │  • item_sim (cosine co-occurrence)        │
              │  • user_factors / item_factors (SVD)      │
              │  • seg_age / seg_gender / seg_country     │
              └──────────────┬───────────────────────────┘
                             │ disimpan di app.state.rec
                             ▼
   GET /  (home) ──► get_user_data(user) ──► (ur, owned, demo)
                     └─► rec.recommend_for(ur, demo, owned, k=12, mode="hybrid")
                         ├─ _demo_scores(demo)      (demographic)
                         ├─ _ib_scores(ur)          (item-based CF)
                         ├─ _svd_scores(ur)         (SVD)
                         └─ bobot adaptif _hybrid_weights(len(ur))
                             ▼
                         top-12 game_id → home.html ("Recommended for You")

   GET /game/{id} ──► rec.similar_games(id, 6)
                      └─ item_sim[i] → top-6 → detail.html ("Game Serupa")
```

## Glosarium variabel gabungan (ringkas)

| Variabel | Tipe | Arti |
|---|---|---|
| `rec` | `HybridRecommender` | Objek model, disimpan di `app.state.rec`. |
| `gids` | `ndarray` (1994,) | Daftar `game_id` sesuai urutan baris `games`. |
| `idx` | `dict[int,int]` | `game_id → posisi` (0..1993). |
| `uidx` | `dict[int,int]` | `user_id → posisi` (0..5004). |
| `n_items`, `n_users` | `int` | 1994 dan 5005 (5000 seed + 5 user web yang dirating). |
| `quality` | `ndarray` | `positive_ratio / 100` per game. |
| `pop` | `ndarray` | Popularitas 0–1: `log1p(jumlah rating ≥4) / maks`. |
| `global_mean` | `float` | Rata-rata seluruh rating (≈ 4.1504). |
| `user_mean` | `ndarray` | Rata-rata rating tiap user. |
| `R` | `csr_matrix` | Matriks residual `rating − user_mean` (user × item). |
| `user_factors`, `item_factors` | `ndarray` (5005×16, 1994×16) | Faktor laten SVD. |
| `co` | `ndarray` (1994×1994) | Jumlah user yang merating dua game sekaligus. |
| `item_sim` | `ndarray` (1994×1994) | Cosine co-occurrence + shrinkage. |
| `item_norms` | `ndarray` | Jumlah rating per item (dipakai cek item kosong). |
| `seg_age`, `seg_gender`, `seg_country` | `dict` | Skor bobot positif per segmen dan per game. |
| `demo_map` | `dict[int,tuple]` | `user_id → (age_group, gender, country)`. |
| `ur` | `dict[int,int]` | Rating user yang sedang direkomendasikan. |
| `owned` | `set[int]` | Game yang sudah dimiliki user (dikeluarkan dari hasil). |
| `demo` | `tuple` / `None` | `(age_group, gender, country)` user web. |
| `demo_options()` | `dict` | Pilihan form onboarding: age_groups, genders, countries. |
| `demo_scores()` | `ndarray` | Skor demographic 0–1 untuk semua game. |
| `demo_weights` | `tuple` | `(w_demo, w_ib, w_svd)` sesuai jumlah rating. |

Detail lengkap tiap variabel ada di dokumen 10.

## Rumus dalam satu halaman

```
pop[i]           = ln(1 + count(rating ≥ 4 untuk game i)) / max(ln(1 + count))
resid            = rating − user_mean[user]
SVD              = svds(R, k=16) → user_factors (u·s), item_factors (vt.T)

co[i,j]          = jumlah user yang merating i dan j
cosine_biner(i,j)= co[i,j] / sqrt(|i| · |j|)
item_sim[i,j]    = cosine_biner(i,j) × co[i,j] / (co[i,j] + 10)

segmen(k,g)      = Σ max(rating − 2, 0) untuk game g di segmen k, dinormalisasi 0–1
demo_score(g)    = (0.5·age + 0.25·gender + 0.25·country) / total_bobot, dinormalisasi 0–1

ib_score(g)      = Σ_k w_k · item_sim[g, k],   w_k = max(rating_k − 2, 0)
svd_score(g)     = user_mean + item_factors[g] · user_factor → dinormalisasi 0–1

skor_hybrid(g)   = w_demo·demo(g) + w_ib·ib(g) + w_svd·svd(g) + 0.02·quality(g)
                   bobot: 0 rating → (1.00, 0.00, 0.00)
                          1–4      → (0.60, 0.25, 0.15)
                          ≥ 5      → (0.15, 0.70, 0.15)
skor[owned]      = −∞
hasil            = k game_id dengan skor tertinggi
```
