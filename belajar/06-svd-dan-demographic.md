# 06 — Dua Komponen Lain: SVD & Demographic Filtering

**Pertanyaan inti:** *Apa itu faktor laten (SVD), dan bagaimana atribut
demografis menebak selera user?*

> Sebelum: [05 — Item-based CF](05-item-based-cf.md). Sesudah: [07 — Hybrid & Route](07-hybrid-dan-route.md).

---

## 1. Model-based CF: SVD (`_svd_scores`)

### Idenya

SVD merangkum matriks rating menjadi **16 faktor laten** — 16 "pola
tersembunyi" yang menjelaskan sebagian besar selera user. Misalnya faktor 1
bisa jadi "suka game kompetitif", faktor 2 "suka game cerita", dst. (faktor
laten tidak punya nama — itu abstraksi matematis).

### Kode

```python
# recommender_hybrid.py:284-309
def _svd_scores(self, ur, uid=None):
    if uid is not None and int(uid) in self.uidx:
        row = self.uidx[int(uid)]
        pred = self.user_mean[row] + self.item_factors @ self.user_factors[row]
    elif ur:
        item_ids, vals = [], []
        for g, rating in ur.items():
            i = self.idx.get(int(g))
            if i is not None and rating is not None:
                item_ids.append(i)
                vals.append(float(rating))
        if not item_ids:
            return self.pop.copy()
        vals = np.asarray(vals, dtype=np.float32)
        mean_u = float(vals.mean())
        u_fac = (vals - mean_u) @ self.item_factors[item_ids]
        pred = mean_u + self.item_factors @ u_fac
    else:
        return self.pop.copy()

    pred = np.asarray(pred, dtype=np.float32)
    mn, mx = float(pred.min()), float(pred.max())
    if mx > mn:
        pred = (pred - mn) / (mx - mn)
    return pred
```

| Baris | Penjelasan |
|---|---|
| `286-288` | **Kasus 1 — user dataset** (`uid` ada di `uidx`): prediksi = `user_mean + item_factors · user_factors[uid]`. Ini perkalian `(1994×16) @ (16,)` → 1994 angka. |
| `289-301` | **Kasus 2 — user web** (tanpa `uid`, tapi ada `ur`): faktor user ditaksir dari rating-nya: `(rating − mean) @ item_factors[item]`, lalu `mean_u + item_factors @ u_fac`. |
| `302-303` | **Kasus 3 — tidak ada rating** → fallback `self.pop` (popularitas). |
| `305-308` | normalisasi prediksi ke 0–1. |

### Bedah sintaks: `@` (matmul) dengan vektor

`self.item_factors @ self.user_factors[row]`:
`item_factors` shape `(1994, 16)`, `user_factors[row]` shape `(16,)` →
hasil shape `(1994,)`. Tiap game = titik-titik (dot product) antara faktor
game dan faktor user. **Analogi:** tiap game punya "koordinat 16 angka", tiap
user juga; makin searah, makin tinggi prediksinya.

### Bedah sintaks: `(vals - mean_u) @ self.item_factors[item_ids]`

`vals - mean_u` = residual rating user web; `item_factors[item_ids]` = faktor
item-item yang dirating → hasilnya vektor 16 angka: "faktor user yang
ditaksir". Lalu dipakai untuk memprediksi semua item.

### Contoh nyata (user demo)

Akun demo (user web, tanpa `uid`) merating 6 game. Setelah rating, skor SVD
yang dinormalisasi untuk 4 game teratas: **Cyberpunk 2077 (0.160), Rust
(0.155), Portal 2 (0.143), Team Fortress 2 (0.134)**.

> **KOREKSI umum:** SVD **tidak** menghitung kemiripan antar-game.
> Ia memprediksi *rating* lewat pola laten. Kemiripan antar-game adalah
> pekerjaan item-based CF (dokumen 05).

---

## 2. Demographic Filtering (`_build_demographics` & `_demo_scores`)

### 2.1 Membangun tabel segmen (baris 140-168)

```python
# recommender_hybrid.py:140-158
def _build_demographics(self, ratings, seed_demo, user_demo):
    r = ratings[["user_id", "game_id", "rating"]].copy()

    demo_map = {}
    if seed_demo is not None and len(seed_demo):
        for row in seed_demo.itertuples(index=False):
            demo_map[int(row.user_id)] = (
                row.age_group, row.gender, row.country)
    if user_demo is not None and len(user_demo):
        for row in user_demo.itertuples(index=False):
            demo_map[int(row.user_id)] = (
                row.age_group, row.gender, row.country)

    self.demo_map = demo_map
    lookup = lambda u: demo_map.get(int(u), (None, None, None))
    r["age"] = r["user_id"].map(lambda u: lookup(u)[0])
    r["gender"] = r["user_id"].map(lambda u: lookup(u)[1])
    r["country"] = r["user_id"].map(lambda u: lookup(u)[2])
```

| Baris | Penjelasan |
|---|---|
| `142` | ambil 3 kolom rating. |
| `144-152` | `demo_map`: `user_id → (age, gender, country)` dari **dua** tabel (seed + user web). |
| `155` | `lookup` = fungsi cari; kalau user tidak ada → `(None, None, None)`. |
| `156-158` | tempelkan 3 atribut itu ke tiap baris rating. |

```python
# recommender_hybrid.py:160-168
    def seg_table(cols):
        """dict[(key, game_id)] -> skor bobot positif (rating-2)+ segmen."""
        g = r.dropna(subset=cols).groupby(cols + ["game_id"])["rating"]
        w = np.maximum(g.sum() - 2.0 * g.count(), 0.0)
        return {k: float(v) for k, v in w.items()}

    self.seg_age = seg_table(["age"])
    self.seg_gender = seg_table(["gender"])
    self.seg_country = seg_table(["country"])
```

**Rumus segmen:**

```
skor_segmen(segmen, game) = Σ max(rating − 2, 0)
```

Artinya: jumlah **bobot positif** (`rating−2`, minimal 0) dari semua rating
game itu oleh user di segmen tersebut. Rating 1–2 → 0, rating 3 → 1, 4 → 2, 5 → 3.

**Bedah pandas:** `g = r.groupby([cols, "game_id"])["rating"]` → objek
groupby. `g.sum()` = jumlah rating, `g.count()` = banyak rating. Jadi
`g.sum() - 2*g.count()` = Σ(rating − 2) per grup. `np.maximum(..., 0)` → tidak
boleh negatif. Hasilnya dict `{(nilai_segmen, game_id): skor}`.

**Contoh nyata:** segmen `18-24` untuk No Man's Sky → `seg_age[('18-24', 275850)] = 380.0`
(jumlah bobot positif dari semua user 18-24 yang merating No Man's Sky).

---

### 2.2 Normalisasi per segmen (`_seg_scores`, baris 170-185)

```python
# recommender_hybrid.py:170-185
def _seg_scores(self, table, key):
    scores = np.zeros(self.n_items, dtype=np.float32)
    hit = 0
    for gid, i in self.idx.items():
        v = table.get((key, gid))
        if v is None or v <= 0:
            continue
        scores[i] = v
        hit += 1
    if hit == 0:
        return None
    mx = float(scores.max())
    if mx > 0:
        scores = scores / mx
    return scores
```

- `table.get((key, gid))` → skor segmen `key` untuk game `gid` (dari dict).
- Skor ditaruh di posisi `i = idx[gid]` → vektor 1.994 angka.
- `scores / mx` → normalisasi 0–1.
- `hit == 0` → `None` (segmen tidak punya data).

**Contoh nyata:** untuk segmen `18-24`, No Man's Sky dapat skor mentah 380 —
yang tertinggi di segmen itu → setelah normalisasi **1.0**.

---

### 2.3 Menggabungkan tiga atribut (`_demo_scores`, baris 187-216)

```python
# recommender_hybrid.py:187-216
def _demo_scores(self, demo):
    if demo is None or any(x is None for x in demo):
        return self.pop.copy()  # tanpa data demografis -> fallback popularitas

    age, gender, country = demo
    parts = []
    for table, key, w in (
        (self.seg_age, age, W_AGE),
        (self.seg_gender, gender, W_GENDER),
        (self.seg_country, country, W_COUNTRY),
    ):
        sc = self._seg_scores(table, key)
        if sc is not None:
            parts.append((sc, w))

    if not parts:
        return self.pop.copy()

    total_w = sum(w for _, w in parts)
    combined = np.zeros(self.n_items, dtype=np.float32)
    for sc, w in parts:
        combined += (w / total_w) * sc

    mx = float(combined.max())
    if mx > 0:
        combined = combined / mx
    return combined.astype(np.float32)
```

| Baris | Penjelasan |
|---|---|
| `189-190` | tanpa demografis → fallback **popularitas**. |
| `192-201` | ambil skor 3 segmen (age 0.5, gender 0.25, country 0.25 — `recommender_hybrid.py:29`); kalau segmen kosong, dilewati. |
| `203-204` | tidak ada segmen sama sekali → popularitas. |
| `208-211` | gabung berbobot, **bobot dinormalisasi** atas atribut yang tersedia. |
| `213-216` | normalisasi akhir 0–1. |

**Rumus:**

```
demo_score(g) = [0.5·age(g) + 0.25·gender(g) + 0.25·country(g)] / total_bobot
```

**Contoh nyata** — akun demo (`18-24, Male, Indonesia`) untuk No Man's Sky:

| Atribut | Skor segmen (0–1) | Bobot | Kontribusi |
|---|---|---|---|
| age `18-24` | 1.000 | 0.50 | 0.500 |
| gender `Male` | 0.550 | 0.25 | 0.1376 |
| country `Indonesia` | 0.803 | 0.25 | 0.2008 |
| **total** | | | **0.838** → setelah normalisasi = **1.0** |

Hasil akhir `_demo_scores` (5 teratas): **No Man's Sky (1.000), Borderlands 2
(0.788), Arma 3 (0.733), Among Us (0.683), Sea of Thieves (0.600)**.

> **KOREKSI umum:** demographic **bukan** "rata-rata rating segmen".
> Yang dihitung adalah **jumlah bobot positif** `(rating−2)+` — ini
> mengutamakan game yang *sering* disukai segmen itu, bukan yang nilainya tinggi
> tapi hanya dirating 1 orang.

---

## 3. Tabel pembanding (yang mudah tertukar)

| | Item-based CF (`_ib_scores`) | SVD (`_svd_scores`) |
|---|---|---|
| Sumber sinyal | co-occurrence antar-game | 16 faktor laten |
| Apa yang dihasilkan | kemiripan ke game yang dirating user | prediksi rating tiap game |
| Butuh user rating? | ya (kalau kosong → nol) | ya (kalau kosong → fallback pop) |
| Hasil mentah | jumlah `w × item_sim` | `user_mean + faktor · faktor` |
| Normalisasi | bagi maksimum | min–max 0–1 |

| | `_seg_scores` (per segmen) | `_demo_scores` (gabungan) |
|---|---|---|
| Masukan | satu tabel segmen + satu nilai (mis. "18-24") | `demo` = (age, gender, country) |
| Keluaran | vektor 0–1 satu segmen | vektor 0–1 gabungan 3 atribut |

| | `quality` (`positive_ratio/100`) | `pop` |
|---|---|---|
| Sumber | ulasan positif game (0–1) | jumlah rating ≥4 (log, 0–1) |
| Dipakai untuk | tie-breaker `GAMMA = 0.02` | mode `pop`, tie-breaker `BETA = 0.05`, fallback |

---

## 4. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Isi | Contoh nyata |
|---|---|---|---|
| `user_factors` | ndarray (5005,16) | faktor user SVD | — |
| `item_factors` | ndarray (1994,16) | faktor item SVD | — |
| `uid` | int / None | user_id dataset (opsional) | `None` untuk user web |
| `u_fac` | ndarray (16,) | taksiran faktor user web | — |
| `pred` | ndarray (1994,) | prediksi rating | dinormalisasi 0–1 |
| `demo_map` | dict | user → atribut | `demo_map[17]=('18-24','Male','Indonesia')` |
| `seg_age` | dict | `(age, gid) → skor` | `seg_age[('18-24', 275850)]=380.0` |
| `seg_gender` | dict | `(gender, gid) → skor` | `seg_gender[('Male', 275850)]=497.0` |
| `seg_country` | dict | `(country, gid) → skor` | `seg_country[('Indonesia', 275850)]=408.0` |
| `W_AGE`, `W_GENDER`, `W_COUNTRY` | float | bobot atribut | `0.5, 0.25, 0.25` |
| `parts` | list[tuple] | (skor, bobot) segmen yang tersedia | — |
| `combined` | ndarray (1994,) | skor gabungan 0–1 | No Man's Sky = 1.0 |
| `SVD_FACTORS` | int | jumlah faktor | `16` |

---

## 5. Kasus tepi

- **`demo` None / atribut None** → `_demo_scores` = `self.pop` (popularitas).
- **Semua segmen kosong** → `self.pop`.
- **Hanya sebagian atribut tersedia** → bobot dinormalisasi atas yang ada
  (mis. hanya age → bobot age jadi 1.0).
- **User web tanpa `uid`** → SVD memakai `ur`; kalau `ur` kosong → `self.pop`.
- **Segmen tidak punya data (`hit == 0`)** → `_seg_scores` mengembalikan `None`.
- **`svds` gagal** → faktor nol; `_svd_scores` tetap jalan (prediksi nol →
  min–max aman karena `mx > mn` dicek).

---

## 6. Inti sarinya

1. **SVD** = 16 faktor laten dari matriks residual; prediksi rating =
   `user_mean + item_factors · user_factor`, dinormalisasi 0–1.
2. Untuk **user web** (tanpa `uid`), faktor user ditaksir dari ratingnya
   (`(rating − mean) @ item_factors`).
3. **Demographic** = jumlah bobot positif `(rating−2)+` per segmen per game,
   dinormalisasi per segmen.
4. `_demo_scores` menggabung age (0.5) + gender (0.25) + country (0.25),
   bobot dinormalisasi bila ada atribut yang tidak tersedia.
5. Tanpa data demografis → fallback **popularitas**.
6. Tiga komponen (demographic, item-based, SVD) berbeda sinyal dan berbeda
   rumus — jangan tertukar.

---

## 7. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Apa itu faktor laten?" | Pola tersembunyi (16 angka) yang diringkas SVD dari matriks rating. |
| "Kenapa residual (rating − mean user), bukan rating langsung?" | Supaya perbedaan skala tiap user (ada yang selalu kasih 5) tidak mendominasi. |
| "Bagaimana SVD menangani user baru?" | Faktor user ditaksir dari ratingnya: `(rating − mean) @ item_factors`. |
| "Kenapa demographic pakai `(rating−2)+`?" | Hanya rating ≥3 yang dianggap sinyal positif; mengutamakan yang sering disukai segmen. |
| "Kenapa bobot age lebih besar (0.5)?" | Asumsi umur paling informatif; gender & negara 0.25. Bisa diubah di konstanta. |
| "Kenapa fallback ke popularitas?" | Kalau tidak ada data demografis, tidak ada sinyal lain untuk user baru. |
