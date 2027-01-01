# 04 — Representasi Data: Mengubah Rating Jadi Matriks

**Pertanyaan inti:** *Bagaimana rating (dan atribut) diubah menjadi angka yang
bisa dihitung?*

> Sebelum: [03 — Startup & State](03-startup-dan-state.md). Sesudah: [05 — Item-based CF](05-item-based-cf.md).

---

## 1. Konsep: semua skor adalah vektor panjang 1.994

`HybridRecommender` menyimpan semua angka untuk **setiap game** dalam vektor
panjang `n_items = 1994`. Indeks 0..1993 adalah **posisi**, bukan `game_id`.

```python
# recommender_hybrid.py:64-68
def __init__(self, games, ratings, seed_demographics, user_demographics=None):
    self.games = games.reset_index(drop=True)
    self.gids = self.games["game_id"].to_numpy()
    self.idx = {int(g): i for i, g in enumerate(self.gids)}
    self.n_items = len(self.gids)
```

| Baris | Penjelasan |
|---|---|
| `65` | `reset_index(drop=True)` → indeks 0..1993 bersih. |
| `66` | `gids` = array `game_id` sesuai posisi. Contoh: `gids[17] = 440` (Team Fortress 2), `gids[520] = 275850` (No Man's Sky). |
| `67` | `idx` = kebalikannya: `game_id → posisi`. Contoh: `idx[275850] = 520`. |
| `68` | jumlah game = 1.994. |

**Analogi:** `gids` itu "daftar nama di loker", `idx` itu "denah loker → nama".
Semua perhitungan bekerja dengan **nomor loker** (indeks); `gids` dipakai
untuk mengembalikan hasil ke `game_id`.

### Bedah sintaks: `dict` comprehension + `enumerate`

```python
self.idx = {int(g): i for i, g in enumerate(self.gids)}
```
`enumerate(array)` memberi `(posisi, nilai)`. Dijalankan → `{113020: 0,
249050: 1, ..., 275850: 520, ...}`.

### `quality` (baris 70-71)

```python
self.quality = self.games["positive_ratio"].fillna(
    0).to_numpy(dtype=np.float32) / 100.0
```
`positive_ratio` (persen ulasan positif, 0–100) → `fillna(0)` isi kosong 0 →
`to_numpy` jadi array → `/100` jadi 0–1. Contoh: No Man's Sky `positive_ratio=76`
→ `quality = 0.76`. Dipakai sebagai **tie-breaker** kecil (`GAMMA = 0.02`).

---

## 2. Data rating: buang duplikat & saring katalog (baris 73-84)

```python
# recommender_hybrid.py:74-84
r = ratings.drop_duplicates(["user_id", "game_id"]).copy()
r = r[r["game_id"].isin(self.idx)]
if len(r) == 0:
    r = pd.DataFrame({"user_id": [], "game_id": [], "rating": []})

self.uidx = {int(u): i for i, u in enumerate(r["user_id"].unique())}
self.n_users = max(len(self.uidx), 1)

ui = r["user_id"].map(self.uidx).to_numpy(dtype=np.int64)
ii = r["game_id"].map(self.idx).to_numpy(dtype=np.int64)
rv = r["rating"].to_numpy(dtype=np.float32)
```

| Baris | Penjelasan |
|---|---|
| `74` | buang pasangan `(user_id, game_id)` ganda. |
| `75` | hanya game yang ada di katalog (`isin(self.idx)`). |
| `76-77` | kalau kosong, buat DataFrame kosong berkolom sama (menghindari error). |
| `79` | `uidx` = `user_id → posisi` (0..5004). |
| `80` | `n_users` = 5005; `max(..., 1)` mencegah 0. |
| `82-84` | ubah kolom jadi array **indeks** (`ui`, `ii`) dan **rating** (`rv`). |

Contoh nyata: `ui[0]=0`, `ii[0]=887`, `rv[0]=5` — baris pertama rating user
2043000 untuk game 431960 dengan rating 5.

> **KOREKSI umum:** `ui`, `ii`, `rv` adalah **array numpy**, bukan DataFrame.
> Karena itu bisa langsung dipakai di `np.bincount` (lihat bagian 3).

---

## 3. Popularitas — `np.bincount` + `np.log1p` (baris 86-89)

```python
# recommender_hybrid.py:86-89
high = rv >= 4
pop = np.bincount(ii[high], minlength=self.n_items).astype(np.float32)
self.pop = np.log1p(pop) / max(float(np.log1p(pop).max()), 1e-9)
```

### Bedah sintaks: `np.bincount`

`np.bincount(x, minlength=n)` **menghitung kemunculan** tiap angka di `x`.

Contoh kecil:
```python
np.bincount([0, 1, 1, 2], minlength=4)  # → [1, 2, 0, 0]
```
Artinya: angka 0 muncul 1×, angka 1 muncul 2×, angka 2 muncul 0×, angka 3 0×.

Di sini: `ii[high]` = indeks game yang ratingnya ≥ 4; `bincount` = jumlah
rating ≥ 4 **per game**. Contoh nyata: Team Fortress 2 (idx 17) punya 363
rating ≥ 4; game terbanyak juga 363 → `log1p(363) / log1p(363) = 1.0` →
`pop[idx[440]] = 1.0`. Witcher 3 (idx 559): 253 → `log1p(253)/log1p(363) ≈ 0.939`.

### Bedah sintaks: `np.log1p` dan kenapa dibagi `max`

- `np.log1p(x)` = `ln(1 + x)` — meredam angka besar (363 → 5.897).
- dibagi `max(log1p(pop))` → skala 0–1. `max(..., 1e-9)` mencegah bagi nol.

**Kenapa `log1p`?** Tanpa log, game populer (363) akan 10× lebih besar dari
game sedang (36) dan menenggelamkan sinyal lain. Dengan log selisihnya lebih
halus. Hasil akhirnya adalah vektor `self.pop` panjang 1.994.

---

## 4. Mean per user & matriks residual `R` (baris 91-102)

```python
# recommender_hybrid.py:91-102
self.global_mean = float(rv.mean()) if len(rv) else 3.0
sum_u = np.bincount(ui, weights=rv, minlength=self.n_users)
cnt_u = np.bincount(ui, minlength=self.n_users)
self.user_mean = np.where(
    cnt_u > 0, sum_u / np.maximum(cnt_u, 1), self.global_mean
).astype(np.float32)

resid = rv - self.user_mean[ui]
self.R = csr_matrix((resid, (ui, ii)),
                    shape=(self.n_users, self.n_items),
                    dtype=np.float32)
```

### Bedah sintaks: `np.bincount` dengan `weights`

`np.bincount(ui, weights=rv)` = **menjumlahkan** rating per user (bukan
menghitung banyaknya). Contoh kecil:
```python
ui = [0, 0, 1]; rv = [5, 3, 4]
np.bincount(ui, weights=rv, minlength=2)  # → [8.0, 4.0]  (user 0: 5+3; user 1: 4)
cnt_u = np.bincount(ui, minlength=2)      # → [2, 1]
user_mean = [8/2, 4/1] = [4.0, 4.0]
```

### Bedah sintaks: `np.where` & `np.maximum`

`np.where(kondisi, nilai_benar, nilai_salah)` = if-else versi array.
`np.maximum(cnt_u, 1)` = cegah pembagian nol (user tanpa rating → mean
`global_mean`).

### Bedah sintaks: indexing dengan array (`self.user_mean[ui]`)

`self.user_mean[ui]` mengambil mean milik **setiap baris rating** sesuai user-nya
(fancy indexing). `resid = rv - self.user_mean[ui]` → residual tiap rating.
Contoh nyata: user 2043000 punya mean 3.7391; ratingnya 5 untuk game 431960 →
resid = 5 − 3.7391 = **1.2609**. Nilai ini masuk ke `self.R[0, 887]`.

### Bedah sintaks: `csr_matrix`

`csr_matrix((data, (row, col)), shape=(n_users, n_items))` = matriks sparse
(CSR) yang hanya menyimpan sel **yang terisi**. 52.293 rating dari
5005×1994 = 9.980.000 sel → kepadatan hanya **0,52%**, jadi sparse sangat
hemat memori. `R[0, 887] = 1.2609`; sel yang tidak ada nilainya dianggap 0.

---

## 5. SVD pada matriks residual (baris 104-117)

```python
# recommender_hybrid.py:104-117
self.user_factors = np.zeros((self.n_users, SVD_FACTORS), dtype=np.float32)
self.item_factors = np.zeros((self.n_items, SVD_FACTORS), dtype=np.float32)
if len(rv) > 0:
    k = min(SVD_FACTORS, max(1, min(self.n_users, self.n_items) - 1))
    try:
        u, s, vt = svds(self.R, k=k)
        order = np.argsort(-s)
        u = u[:, order] * s[order]
        vt = vt[order, :]
        self.user_factors = u.astype(np.float32)
        self.item_factors = vt.T.astype(np.float32)
    except Exception:
        pass
```

| Baris | Penjelasan |
|---|---|
| `105-106` | siapkan array nol ukuran `(5005, 16)` dan `(1994, 16)`. |
| `108` | `k = 16` (tidak melebihi ukuran matriks). |
| `110` | `svds(R, k=16)` → dekomposisi matriks residual: `u` (5005×16), `s` (16 nilai singular), `vt` (16×1994). |
| `111` | `np.argsort(-s)` → urutkan dari nilai singular terbesar. |
| `112` | `u = u[:, order] * s[order]` → kalikan faktor user dengan nilai singular. |
| `113` | urutkan `vt` sesuai. |
| `114-115` | simpan `user_factors` (5005×16) dan `item_factors` = `vt.T` (1994×16). |
| `116-117` | kalau `svds` gagal (data sedikit), faktor tetap nol. |

### Bedah sintaks: `np.argsort`

`np.argsort(x)` mengembalikan **posisi** yang membuat `x` terurut naik.
Tanda minus `-s` → urut **menurun**. Contoh:
```python
s = np.array([0.2, 0.9, 0.5, 0.7])
np.argsort(-s)  # → [1, 3, 2, 0]  (0.9, 0.7, 0.5, 0.2)
```

### Bedah sintaks: `u[:, order]` dan `* s[order]`

`u[:, order]` = ambil semua baris, kolom sesuai urutan `order`. `* s[order]`
= tiap kolom dikali nilai singularnya. Hasilnya faktor user yang sudah
"berbobot".

> **KOREKSI umum:** SVD di sini **bukan** untuk menghitung skor akhir.
> Ia hanya menyiapkan `user_factors` & `item_factors`; prediksi ratingnya
> dilakukan di `_svd_scores` (dokumen 06).

---

## 6. Item similarity: co-occurrence (baris 119-132)

```python
# recommender_hybrid.py:119-132
B = csr_matrix((np.ones(len(rv), dtype=np.float32), (ui, ii)),
               shape=(self.n_users, self.n_items), dtype=np.float32)
self.co = np.asarray((B.T @ B).toarray(), dtype=np.float32)
pop_item = np.diag(self.co).copy()
norms = np.sqrt(np.maximum(pop_item, 1e-9))
S = self.co / (np.outer(norms, norms) + 1e-9)
S = S * (self.co / (self.co + IB_SHRINK))
self.item_sim = S.astype(np.float32)
self.item_norms = pop_item
```

| Baris | Penjelasan |
|---|---|
| `122-123` | `B` = matriks biner user×item (1 bila user merating item). |
| `125` | `B.T @ B` = jumlah user yang merating item i **dan** item j → `co` (1994×1994). |
| `126` | diagonal `co` = jumlah rating tiap item. |
| `127` | `norms` = akar jumlah rating tiap item. |
| `129` | cosine biner: `co[i,j] / (√|i| · √|j|)` — pakai `np.outer` (perkalian luar). |
| `130` | shrinkage keyakinan: `× co/(co+10)` — redam pasangan dengan sedikit co-rating. |
| `131-132` | simpan `item_sim` dan `item_norms`. |

### Bedah sintaks: `np.diag`, `np.outer`, `np.asarray`

- `np.diag(co)` = ambil elemen diagonal (jumlah rating per item).
- `np.outer(a, b)` = matriks `a[i]*b[j]` — di sini `norms[i]*norms[j]`.
- `np.asarray(...)` = ubah ke ndarray.

Detail rumus & contoh ada di [05 — Item-based CF](05-item-based-cf.md).

---

## 7. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Ukuran | Contoh nyata |
|---|---|---|---|
| `gids` | ndarray int | (1994,) | `gids[17]=440`, `gids[520]=275850` |
| `idx` | dict | 1994 entri | `idx[275850]=520` |
| `uidx` | dict | 5005 entri | `uidx[2043000]=0` |
| `n_items` | int | — | `1994` |
| `n_users` | int | — | `5005` |
| `quality` | ndarray float | (1994,) | `quality[idx[275850]]=0.76` |
| `ui` | ndarray int | (52309,) | `ui[0]=0` |
| `ii` | ndarray int | (52309,) | `ii[0]=887` |
| `rv` | ndarray float | (52309,) | `rv[0]=5` |
| `high` | ndarray bool | (52309,) | `rv>=4` |
| `pop` | ndarray float | (1994,) | `pop[idx[440]]=1.0`, `pop[idx[292030]]=0.939` |
| `global_mean` | float | — | `4.1504` |
| `sum_u`, `cnt_u` | ndarray | (5005,) | jumlah & banyak rating per user |
| `user_mean` | ndarray float | (5005,) | `user_mean[0]=3.7391` |
| `resid` | ndarray float | (52309,) | `resid[0]=1.2609` |
| `R` | csr_matrix | (5005, 1994) | `R[0, 887]=1.2609`, nnz=52309 |
| `user_factors` | ndarray float | (5005, 16) | — |
| `item_factors` | ndarray float | (1994, 16) | — |
| `B` | csr_matrix | (5005, 1994) | biner |
| `co` | ndarray float | (1994, 1994) | `co[idx[10], idx[240]]=9` |
| `item_sim` | ndarray float | (1994, 1994) | `item_sim[idx[10], idx[240]]=0.0677` |
| `item_norms` | ndarray | (1994,) | `item_norms[idx[10]]=36` |

---

## 8. Kasus tepi di `__init__`

- **Data rating kosong** → DataFrame kosong dibuat (`76-77`), `global_mean=3.0`,
  SVD dilewati (faktor nol).
- **Duplikat (user, game)** → dibuang (`74`).
- **Game tidak ada di katalog** → disaring (`75`).
- **Rating 1–2** → tidak dihitung untuk popularitas (`rv >= 4`).
- **User tanpa rating** → `user_mean = global_mean` (via `np.maximum`).
- **`svds` gagal** → `try/except`, faktor tetap nol.

---

## 9. Inti sarinya

1. Semua angka disimpan sebagai vektor panjang `n_items = 1994`; `idx` memetakan
   `game_id → posisi`, `gids` sebaliknya.
2. `pop` = `log1p(jumlah rating ≥ 4) / maks` (0–1) lewat `np.bincount`.
3. `user_mean` dihitung dengan `bincount(weights=rv)`; `R` = residual
   `rating − user_mean` dalam matriks sparse (kepadatan 0,52%).
4. SVD (`svds`, 16 faktor) menyiapkan `user_factors` & `item_factors`.
5. `item_sim` = cosine co-occurrence biner × shrinkage `co/(co+10)`.
6. Semua ini dihitung **sekali** di `__init__` saat startup.

---

## 10. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kenapa matriksnya sparse?" | 52.293 rating dari 5005×1994 ≈ 10 juta sel → hanya 0,52% terisi. |
| "Apa itu residual?" | `rating − rata-rata user`, supaya orang yang selalu kasih 5 tidak mendominasi. |
| "Kenapa `log1p` untuk popularitas?" | Meredam game yang ratingnya jauh lebih banyak, lalu diskala 0–1. |
| "Apa arti 16 faktor SVD?" | 16 pola laten tersembunyi; cukup untuk data sparse ini. |
| "Apa fungsi `np.bincount` di sini?" | Menghitung jumlah rating ≥4 per game dan menjumlahkan rating per user. |
| "Kenapa `item_sim` dikali `co/(co+10)`?" | Shrinkage: pasangan game dengan sedikit co-rating diredam agar tidak menipu. |
