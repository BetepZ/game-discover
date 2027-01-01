# 05 — Item-based Collaborative Filtering

**Pertanyaan inti:** *Bagaimana sistem tahu dua game mirip, dan bagaimana itu
dipakai untuk merekomendasikan?*

> Sebelum: [04 — Representasi Data](04-representasi-data.md). Sesudah: [06 — SVD & Demographic](06-svd-dan-demographic.md).

---

## 1. Idenya

Dua game dianggap mirip kalau **banyak user yang sama merating keduanya**
(co-occurrence). Ini murni dari pola rating, **bukan** dari tags.

Contoh nyata: Counter-Strike (game_id 10) punya **36** rating. Yang paling
sering dirating user yang sama:

| Game lain | co-rating dengan CS | jumlah rating game itu | item_sim |
|---|---|---|---|
| Counter-Strike: Condition Zero | 9 | 24 | 0.145 |
| Counter-Strike: Source | 9 | 110 | 0.0677 |
| Half-Life 2 | 10 | 178 | 0.0625 |
| Insurgency | 6 | 44 | 0.0565 |
| Day of Defeat: Source | 4 | 15 | 0.0492 |
| Half-Life: Opposing Force | 5 | 34 | 0.0476 |

Hasilnya masuk akal: game FPS yang sekeluarga dengan Counter-Strike.

---

## 2. Rumus `item_sim` (dari dokumen 04, baris 119-132)

```
co[i,j]           = jumlah user yang merating item i dan item j
cosine_biner(i,j) = co[i,j] / (√|i| × √|j|)         |i| = jumlah rating item i
item_sim[i,j]     = cosine_biner(i,j) × co[i,j] / (co[i,j] + 10)
```

### Contoh hitung nyata: CS:Condition Zero (`co=9, |CZ|=24`) vs CS:Source (`co=9, |CS:S|=110`):

```
CS–CZ:     cosine = 9 / (√36 × √24) = 9 / (6 × 4.899) = 0.3062
           shrink = 9 / (9 + 10) = 0.4737
           item_sim = 0.3062 × 0.4737 = 0.145   ← item_sim[idx[10], idx[80]]
```

```
CS–CS:S:   cosine = 9 / (√36 × √110) = 9 / (6 × 10.488) = 0.1430
           shrink = 9 / (9 + 10) = 0.4737
           item_sim = 0.1430 × 0.4737 = 0.0677  ← item_sim[idx[10], idx[240]]
```

**Kenapa ada shrinkage?** `co` kecil bisa menipu: dua game kebetulan dirating
1 user yang sama akan terlihat mirip. Faktor `co/(co+10)` membuat pasangan
dengan co-rating kecil diredam; makin banyak co-rating, makin mendekati cosine
aslinya.

---

## 3. `_ib_scores(ur)`: skor untuk user yang sudah punya rating

```python
# recommender_hybrid.py:221-250
def _ib_scores(self, ur):
    if not ur:
        return np.zeros(self.n_items, dtype=np.float32)

    item_ids, vals = [], []
    for g, rating in ur.items():
        i = self.idx.get(int(g))
        if i is not None and rating is not None:
            item_ids.append(i)
            vals.append(float(rating))
    if not item_ids:
        return np.zeros(self.n_items, dtype=np.float32)

    w = np.maximum(np.asarray(vals, dtype=np.float32) - 2.0, 0.0)
    if w.sum() <= 0:
        w = np.ones_like(w)

    sim = self.item_sim[item_ids].T @ w        # n_items
    s = np.asarray(sim, dtype=np.float32)
    mx = float(s.max())
    if mx > 0:
        s = s / mx
    return s
```

| Baris | Penjelasan |
|---|---|
| `228-229` | kalau `ur` kosong (cold start) → vektor nol. |
| `231-236` | untuk tiap game yang dirating user: ambil posisi (`idx`) dan ratingnya. |
| `237-238` | kalau tidak ada game valid → vektor nol. |
| `240` | **bobot** tiap rating: `max(rating − 2, 0)` → rating 1–2 = 0, rating 3 = 1, 4 = 2, 5 = 3. |
| `241-242` | kalau semua bobot 0 → anggap 1 semua (supaya tidak nol total). |
| `245` | **skor = Σ bobot × item_sim[game yang dirating]** → vektor panjang 1.994. |
| `246-249` | normalisasi 0–1 (bagi nilai maksimum). |

### Bedah sintaks: `item_sim[item_ids].T @ w`

- `item_sim[item_ids]` → ambil baris-baris game yang dirating user (shape
  `m × 1994`).
- `.T` → transpose jadi `1994 × m`.
- `@ w` → perkalian matriks dengan vektor bobot (`m`). Hasilnya `1994` angka:
  tiap game target = jumlah `w_k × item_sim[target, k]`.

Contoh kecil: user merating game A dengan rating 5 (bobot 3) dan game B dengan
rating 4 (bobot 2). Untuk game C:
`skor(C) = 3 × item_sim[C,A] + 2 × item_sim[C,B]`.

### Contoh nyata (akun demo)

Akun `demo_hybrid` merating 6 game (semua rating 4–5 → bobot 2–3). Setelah
dinormalisasi, skor item-based 4 game teratas: **Fallout 4 (0.231), Destiny 2
(0.226), Rust (0.218), Cyberpunk 2077 (0.198)**. Angka ini lalu dipakai di
hybrid (dokumen 07).

---

## 4. `similar_games(game_id, k=6)`: "Game Serupa" di halaman detail

```python
# recommender_hybrid.py:252-279
def similar_games(self, game_id, k=6):
    if game_id not in self.idx:
        return []
    i = self.idx[int(game_id)]
    if self.item_norms[i] <= 0:
        out = []
        for j in np.argsort(-self.pop):
            if int(self.gids[j]) != int(game_id):
                out.append(int(self.gids[j]))
            if len(out) >= k:
                break
        return out
    sim = self.item_sim[i].copy()
    sim[i] = -np.inf
    order = np.argsort(-sim)
    out = [int(self.gids[j]) for j in order[:k] if np.isfinite(sim[j]) and sim[j] > 0]
    if len(out) < k:
        seen = set(out) | {int(game_id)}
        for j in np.argsort(-self.pop):
            g = int(self.gids[j])
            if g not in seen:
                out.append(g)
                seen.add(g)
            if len(out) >= k:
                break
    return out
```

| Baris | Penjelasan |
|---|---|
| `254-255` | game tidak ada di katalog → list kosong. |
| `256-265` | game belum punya rating (`item_norms ≤ 0`) → fallback: game paling populer. |
| `266` | ambil baris `item_sim` untuk game itu (kemiripan ke semua game). |
| `267` | game itu sendiri diberi `-inf` (tidak boleh muncul). |
| `268-269` | urutkan menurun, ambil yang skornya > 0. |
| `270-278` | kalau kurang dari `k`, lengkapi dengan game populer. |

**Contoh nyata** untuk No Man's Sky (275850): **Elite Dangerous, Cyberpunk
2077, Destiny 2, Fallout 76, Beat Saber, Fallout 4** — semuanya game
open-world/eksplorasi yang mirip secara pola rating.

### Bedah sintaks: `sim[i] = -np.inf` dan `np.isfinite`

`-np.inf` = angka negatif tak hingga → pasti paling bawah saat diurutkan.
`np.isfinite(sim[j])` = cek nilainya bukan `inf`/`nan` sebelum diambil.

---

## 5. Tabel arti variabel

| Nama | Tipe | Isi | Contoh nyata |
|---|---|---|---|
| `ur` | `dict[int,int]` | `{game_id: rating}` user | `{275850: 5, 49520: 4}` |
| `item_ids` | `list[int]` | posisi game yang dirating | `[520, 174, 212, ...]` |
| `vals` | `list[float]` | rating-nya | `[5.0, 4.0, 4.0, ...]` |
| `w` | ndarray float | bobot `max(rating−2, 0)` | `[3.0, 2.0, 2.0, ...]` |
| `item_sim` | ndarray (1994×1994) | kemiripan item | `item_sim[idx[10], idx[240]]=0.0677` |
| `sim` | ndarray (1994,) | skor mentah | — |
| `s` | ndarray (1994,) | skor 0–1 | Fallout 4: `0.231` |
| `i` | int | posisi game yang dibuka | `idx[275850]=520` |
| `order` | ndarray int | urutan posisi | — |
| `co` | ndarray (1994×1994) | jumlah co-rating | `co[idx[10], idx[240]]=9` |
| `item_norms` | ndarray (1994,) | jumlah rating item | `item_norms[idx[10]]=36` |

---

## 6. Kasus tepi

- **`ur` kosong** → `_ib_scores` mengembalikan vektor nol; di hybrid bobot
  `w_ib = 0` untuk cold start, jadi tidak berpengaruh.
- **Semua rating 1–2** → bobot nol semua → diganti 1 semua (`241-242`).
- **Game belum punya rating** → `similar_games` fallback ke popularitas.
- **Game tidak ada di katalog** → `[]`.
- **Item mirip kurang dari `k`** → dilengkapi game populer.
- **Game yang dibuka** → diberi `-inf` supaya tidak muncul sebagai "serupa".

> **KOREKSI umum:** `similar_games` **tidak** memakai tags/genre game.
> Ia hanya melihat baris `item_sim` (co-occurrence rating). Dua game
> berbeda genre pun bisa dianggap mirip kalau banyak user yang sama merating
> keduanya.

---

## 7. Inti sarinya

1. Kemiripan item = **co-occurrence** (berapa banyak user yang merating
   keduanya), bukan tags.
2. `item_sim = cosine biner × shrinkage co/(co+10)`; contoh CS–CS:Source =
   0.0677.
3. `_ib_scores` = jumlah berbobot `max(rating−2, 0) × item_sim` untuk semua
   game, lalu dinormalisasi 0–1.
4. `similar_games` = baris `item_sim` game itu, urutkan, ambil 6 teratas
   (fallback popularitas).
5. Hanya memakai data rating — tidak butuh atribut game sama sekali.

---

## 8. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kenapa item-based, bukan user-based?" | Jumlah item (1.994) lebih sedikit dari user (5.000); co-occurrence antar-item lebih stabil di data sparse. |
| "Apa itu shrinkage?" | Faktor `co/(co+10)` yang meredam kemiripan dari pasangan dengan co-rating sedikit. |
| "Kenapa rating 1–2 tidak menyumbang?" | Bobot `max(rating−2, 0)` → rating 1–2 = 0, agar game yang tidak disukai tidak mendorong rekomendasi. |
| "Kenapa game yang dibuka diberi `-inf`?" | Supaya tidak muncul di daftar "Game Serupa" dirinya sendiri. |
| "Dari mana angka 0.0677?" | `co=9, |CS|=36, |CS:S|=110` → `9/√(36·110) × 9/19 = 0.0677`. |
| "Kalau game belum pernah dirating?" | `similar_games` fallback ke game paling populer. |
