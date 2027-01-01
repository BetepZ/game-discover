# 10 — Glosarium Variabel & Ringkasan Rumus

**Pertanyaan inti:** *Satu halaman untuk mengulang semua variabel dan semua
rumus sebelum presentasi.*

> Sebelum: [09 — Evaluasi & Keterbatasan](09-evaluasi-dan-keterbatasan.md). Sesudah: [README](README.md).

---

## 1. Glosarium variabel — tabel arti variabel (gabungan semua dokumen)

### A. Objek model (`app/recommender_hybrid.py`)

| Variabel | Tipe | Isi | Contoh nyata |
|---|---|---|---|
| `games` | DataFrame | katalog | 1.994 baris |
| `gids` | ndarray int (1994,) | `game_id` per posisi | `gids[17]=440` |
| `idx` | dict | `game_id → posisi` | `idx[275850]=520` |
| `uidx` | dict | `user_id → posisi` | `uidx[2043000]=0` |
| `n_items` | int | jumlah game | `1994` |
| `n_users` | int | jumlah user di matriks | `5005` |
| `quality` | ndarray (1994,) | `positive_ratio/100` | `0.76` (NMS) |
| `pop` | ndarray (1994,) | popularitas 0–1 | `1.0` (TF2) |
| `global_mean` | float | rata-rata semua rating | `4.1504` |
| `user_mean` | ndarray (5005,) | rata-rata rating user | `3.7391` |
| `R` | csr_matrix (5005,1994) | residual | `R[0,887]=1.2609` |
| `user_factors` | ndarray (5005,16) | faktor user SVD | — |
| `item_factors` | ndarray (1994,16) | faktor item SVD | — |
| `co` | ndarray (1994,1994) | jumlah co-rating | `co[idx[10],idx[240]]=9` |
| `item_sim` | ndarray (1994,1994) | cosine biner × shrinkage | `0.0677` |
| `item_norms` | ndarray (1994,) | jumlah rating per item | `36` (CS) |
| `demo_map` | dict | `user → (age, gender, country)` | `demo_map[17]=('18-24','Male','Indonesia')` |
| `seg_age`, `seg_gender`, `seg_country` | dict | `(nilai_segmen, gid) → skor` | `seg_age[('18-24',275850)]=380.0` |
| `W_AGE`, `W_GENDER`, `W_COUNTRY` | float | bobot atribut | `0.5, 0.25, 0.25` |
| `IB_SHRINK` | float | shrinkage co-occurrence | `10.0` |
| `SVD_FACTORS` | int | jumlah faktor | `16` |
| `W_COLD`, `W_FEW`, `W_RICH` | tuple | bobot hybrid | `(1,0,0)`, `(0.6,0.25,0.15)`, `(0.15,0.70,0.15)` |
| `BETA` | float | bobot popularitas mode ib/svd | `0.05` |
| `GAMMA` | float | bobot kualitas tie-breaker | `0.02` |

### B. Variabel di dalam fungsi `HybridRecommender`

| Fungsi | Variabel | Tipe | Isi |
|---|---|---|---|
| `__init__` | `r` | DataFrame | rating bersih (tanpa duplikat, game valid) |
| `__init__` | `ui`, `ii` | ndarray int | posisi user / posisi game per baris rating |
| `__init__` | `rv` | ndarray float | rating per baris |
| `__init__` | `high` | ndarray bool | `rv >= 4` |
| `__init__` | `sum_u`, `cnt_u` | ndarray (5005,) | jumlah & banyak rating per user |
| `__init__` | `resid` | ndarray | `rv − user_mean[ui]` |
| `__init__` | `B` | csr_matrix | matriks biner user×item |
| `__init__` | `pop_item` | ndarray | diagonal `co` (jumlah rating/item) |
| `__init__` | `norms` | ndarray | `√pop_item` |
| `__init__` | `S` | ndarray | `item_sim` sementara |
| `_build_demographics` | `r` | DataFrame | rating + kolom age/gender/country |
| `_build_demographics` | `lookup` | lambda | cari atribut user |
| `_build_demographics` | `seg_table` | fungsi | dict segmen → skor |
| `_seg_scores` | `scores` | ndarray (1994,) | skor mentah segmen |
| `_seg_scores` | `hit` | int | jumlah game yang punya data segmen |
| `_demo_scores` | `parts` | list | `(skor_segmen, bobot)` |
| `_demo_scores` | `combined` | ndarray | gabungan berbobot 0–1 |
| `_ib_scores` | `item_ids`, `vals` | list | posisi & rating game yang dirating |
| `_ib_scores` | `w` | ndarray | bobot `max(rating−2,0)` |
| `_ib_scores` | `sim`, `s` | ndarray (1994,) | skor mentah / 0–1 |
| `similar_games` | `i` | int | posisi game yang dibuka |
| `similar_games` | `sim` | ndarray (1994,) | baris `item_sim[i]` |
| `similar_games` | `order` | ndarray int | urutan posisi |
| `_svd_scores` | `row` | int | posisi user di `uidx` |
| `_svd_scores` | `u_fac` | ndarray (16,) | faktor user web ditaksir |
| `_svd_scores` | `pred` | ndarray (1994,) | prediksi rating 0–1 |
| `recommend_for` | `w_demo,w_ib,w_svd` | float | bobot hybrid |
| `recommend_for` | `score` | ndarray (1994,) | skor akhir |
| `recommend_for` | `order` | ndarray int | urutan posisi |
| `load_recommender` | `seed`, `lib`, `seed_demo`, `user_demo` | DataFrame | data mentah 5 tabel |
| `load_recommender` | `ratings` | DataFrame | `seed` + `lib` |
| `get_user_data` | `ur` | dict | rating user |
| `get_user_data` | `owned` | set | game milik user |
| `get_user_data` | `demo` | tuple/None | atribut demografis |

### C. Variabel route (`app/main.py`)

| Variabel | Tipe | Isi | Contoh |
|---|---|---|---|
| `app.state.rec` | `HybridRecommender` | model | — |
| `app.state.pop_order` | list[int] | urutan indeks by `pop` | — |
| `app.state.genres` | list[str] | 30 genre terbanyak | — |
| `rec_ids` | list[int] | 12 game_id hasil rekomendasi | — |
| `recommended` | list[dict] | metadata game rekomendasi | — |
| `ids` | list[int] | game_id katalog halaman ini | — |
| `mask` | ndarray bool | filter `q`/`tag` | — |
| `pos` | list[int] | posisi lolos filter | — |
| `similar` | list[dict] | 6 game serupa | — |
| `user` | dict | user yang login | `{'user_id':17,'username':'demo_hybrid'}` |
| `conn` | Connection | koneksi SQLite | — |

---

## 2. Semua rumus dalam satu halaman

```
── Popularitas ─────────────────────────────────────────────
pop[i] = ln(1 + count(rating ≥ 4 untuk game i)) / max_i ln(1 + count)

── Residual & SVD ──────────────────────────────────────────
user_mean[u] = mean(rating user u)
resid        = rating − user_mean[user]
R            = sparse(user, item) berisi resid
svds(R, k=16) → u, s, vt
user_factors = u · s        item_factors = vt.T
prediksi(g)  = user_mean + item_factors[g] · user_factor

── Item-based CF ───────────────────────────────────────────
co[i,j]        = jumlah user yang merating i dan j
cosine_biner   = co[i,j] / (√|i| · √|j|)
item_sim[i,j]  = cosine_biner × co[i,j] / (co[i,j] + 10)
ib_score(g)    = Σ_k max(rating_k − 2, 0) · item_sim[g, k]
                 (k = game yang dirating user) → dinormalisasi 0–1

── Demographic ─────────────────────────────────────────────
skor_segmen(s,g) = Σ max(rating − 2, 0)  untuk user segmen s, game g
                   → tiap segmen dinormalisasi 0–1
demo_score(g)    = (0.5·age + 0.25·gender + 0.25·country) / total_bobot
                   → dinormalisasi 0–1

── Hybrid ──────────────────────────────────────────────────
bobot(n_rating):
    0      → (w_demo, w_ib, w_svd) = (1.00, 0.00, 0.00)
    1–4    → (0.60, 0.25, 0.15)
    ≥ 5    → (0.15, 0.70, 0.15)

skor(g) = w_demo·demo_score(g) + w_ib·ib_score(g) + w_svd·svd_score(g)
          + 0.02·quality(g)
skor[owned] = −∞
hasil   = k game_id dengan skor tertinggi
```

---

## 3. Angka kunci untuk presentasi

| Hal | Angka |
|---|---|
| Jumlah game | 1.994 |
| Rating dataset | 52.293 |
| User dataset | 5.000 |
| User di matriks (dataset + web) | 5.005 |
| Kepadatan matriks rating | 0,52% |
| Faktor SVD | 16 |
| Shrinkage item-based | 10 |
| Bobot atribut demografis | 0.5 / 0.25 / 0.25 |
| Tie-breaker kualitas | 0.02 |
| Rekomendasi per home | 12 |
| Game Serupa per detail | 6 |
| Precision@10 hybrid | 0.0366 |
| Recall@10 hybrid | 0.1410 |

---

## 4. Ringkasan 3 komponen dalam 1 kalimat masing-masing

- **Demographic**: "Jumlah bobot rating positif per segmen (umur/gender/negara),
  digabung berbobot — cocok untuk user baru."
- **Item-based CF**: "Jumlah kemiripan co-occurrence game target dengan game
  yang dirating user — cocok saat user sudah punya rating."
- **SVD**: "Prediksi rating dari 16 faktor laten hasil faktorisasi matriks
  residual."

---

## 5. Inti sarinya

1. Semua perhitungan bekerja dengan **posisi** (indeks 0..1993) lewat `idx`/`gids`.
2. Tiga skor 0–1: demographic, item-based, SVD — masing-masing punya rumus
   berbeda (jangan tertukar).
3. Hybrid = jumlah berbobot adaptif + `0.02·quality`, buang `owned`, ambil top-k.
4. `recommend_for` → home; `similar_games` → detail.
5. Semua model dibangun sekali di startup, disimpan di `app.state.rec`.

> **KOREKSI umum:** ada **dua** skala yang mirip tapi berbeda fungsi:
> `pop` (popularitas, dipakai untuk baseline & fallback) dan `quality`
> (persentase ulasan positif, hanya tie-breaker `GAMMA = 0.02`). Jangan
> menyebut keduanya sama.

---

## 6. Kemungkinan pertanyaan dosen (terakhir)

| Pertanyaan | Jawaban singkat |
|---|---|
| "Sebutkan tiga komponen hybrid!" | Demographic, item-based CF, SVD — digabung bobot adaptif (1/0/0 → 0.6/0.25/0.15 → 0.15/0.70/0.15). |
| "Sebutkan rumus hybrid!" | `w_demo·demo + w_ib·ib + w_svd·svd + 0.02·quality`. |
| "Apa itu shrinkage 10?" | Faktor `co/(co+10)` untuk meredam pasangan game dengan co-rating sedikit. |
| "Kenapa 16 faktor SVD?" | Kompromi; 8/16/32/64 diuji cepat, 16 paling baik di data ini. |
| "Apa perbedaan `pop` dan `quality`?" | `pop` = seberapa sering rating ≥4; `quality` = persentase ulasan positif. |
| "Apa yang terjadi setelah `argsort`?" | Ambil `k` posisi teratas → `gids[i]` jadi `game_id` → ditampilkan. |
