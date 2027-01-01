# 07 — Hybrid & Route yang Memanggilnya

**Pertanyaan inti:** *Bagaimana tiga skor digabung, dan bagaimana hasilnya
tampil di halaman?*

> Sebelum: [06 — SVD & Demographic](06-svd-dan-demographic.md). Sesudah: [08 — Kasus Tepi](08-kasus-tepi.md).

---

## 1. Bobot adaptif `_hybrid_weights` (`recommender_hybrid.py:42-60`)

```python
# recommender_hybrid.py:45-51
W_COLD = (1.0, 0.0, 0.0)      # 0 rating: 100% demographic (cold start)
W_FEW = (0.6, 0.25, 0.15)     # 1-4 rating: demographic masih dominan
W_RICH = (0.15, 0.70, 0.15)   # >= 5 rating: CF dominan, demographic pendukung

BETA = 0.05
GAMMA = 0.02
```

```python
# recommender_hybrid.py:54-60
def _hybrid_weights(n_ratings):
    """Bobot (demo, ib, svd) berdasarkan jumlah rating user."""
    if n_ratings <= 0:
        return W_COLD
    if n_ratings < 5:
        return W_FEW
    return W_RICH
```

| Jumlah rating (`len(ur)`) | `w_demo` | `w_ib` | `w_svd` | Arti |
|---|---|---|---|---|
| 0 | 1.00 | 0.00 | 0.00 | cold start — 100% demographic |
| 1–4 | 0.60 | 0.25 | 0.15 | demographic dominan, CF mulai masuk |
| ≥ 5 | 0.15 | 0.70 | 0.15 | CF dominan, demographic pendukung |

> **KOREKSI umum:** "hybrid" di sini adalah gabungan **demographic +
> item-based CF + SVD** — ketiganya berbasis data rating dan atribut user.

---

## 2. `recommend_for` baris per baris (`recommender_hybrid.py:314-349`)

```python
# recommender_hybrid.py:314-325
def recommend_for(self, ur, demo=None, owned=None, uid=None,
                  k=12, mode="hybrid"):
    ur = ur or {}
    owned = set(owned or ()) | set(ur)
```

| Baris | Penjelasan |
|---|---|
| `324` | `ur` None → `{}`. |
| `325` | `owned` = game milik user **ditambah** game yang sudah dirating — keduanya tidak boleh muncul lagi. |

```python
# recommender_hybrid.py:327-341
    if mode == "pop":
        score = self.pop.copy()
    elif mode == "demo":
        score = self._demo_scores(demo)
    elif mode == "ib":
        score = self._ib_scores(ur) + BETA * self.pop
    elif mode == "svd":
        score = self._svd_scores(ur, uid) + BETA * self.pop
    else:  # hybrid
        w_demo, w_ib, w_svd = _hybrid_weights(len(ur))
        score = (w_demo * self._demo_scores(demo)
                 + w_ib * self._ib_scores(ur)
                 + w_svd * self._svd_scores(ur, uid))

    score = score + GAMMA * self.quality
```

| Baris | Penjelasan |
|---|---|
| `327-334` | mode tunggal untuk evaluasi: `pop`, `demo`, `ib`, `svd`. |
| `335-339` | **hybrid**: bobot dari `_hybrid_weights(len(ur))`, lalu jumlah berbobot tiga skor. |
| `341` | tie-breaker: `+ 0.02 × quality` (semua mode). |

```python
# recommender_hybrid.py:343-349
    for g in owned:
        i = self.idx.get(int(g))
        if i is not None:
            score[i] = -np.inf

    order = np.argsort(-score)
    return [int(self.gids[i]) for i in order[:k]]
```

| Baris | Penjelasan |
|---|---|
| `343-346` | game owned/rated diberi skor `-inf` → tidak mungkin terpilih. |
| `348` | urutkan menurun (`-score`). |
| `349` | ambil `k` posisi teratas → ubah ke `game_id` lewat `gids`. |

### Contoh nyata: akun demo setelah 6 rating

`len(ur) = 6 ≥ 5` → bobot `(0.15, 0.70, 0.15)`. Tiga game teratas:

| Game | demo | ib | svd | total = 0.15·demo + 0.70·ib + 0.15·svd + 0.02·quality |
|---|---|---|---|---|
| Fallout 4 | 0.437 | 0.231 | 0.097 | 0.15·0.437 + 0.70·0.231 + 0.15·0.097 + 0.02·0.76 ≈ **0.258** |
| Rust | 0.319 | 0.218 | 0.155 | ≈ **0.241** |
| Cyberpunk 2077 | 0.316 | 0.198 | 0.160 | ≈ **0.226** |

### Contoh nyata: cold start (0 rating)

Bobot `(1, 0, 0)` → skor = `demo + 0.02·quality`. Teratas: **No Man's Sky
(1.015), Borderlands 2 (0.807), Arma 3 (0.751), Among Us (0.702), Sea of
Thieves (0.618)**.

> **KOREKSI umum:** `BETA` (0.05) hanya dipakai mode `ib`/`svd` (mode evaluasi),
> **bukan** di hybrid. Di hybrid tie-breaker-nya `GAMMA` (0.02).

---

## 3. `get_user_data` (`recommender_hybrid.py:371-381`)

```python
# recommender_hybrid.py:371-381
def get_user_data(conn, user_id):
    rows = conn.execute(
        "SELECT game_id, rating FROM library WHERE user_id=?", (user_id,)).fetchall()
    ur = {r["game_id"]: r["rating"] for r in rows if r["rating"]}
    owned = {r["game_id"] for r in rows}
    drow = conn.execute(
        "SELECT age_group, gender, country FROM user_demographics WHERE user_id=?",
        (user_id,)).fetchone()
    demo = (drow["age_group"], drow["gender"], drow["country"]) if drow else None
    return ur, owned, demo
```

| Baris | Penjelasan |
|---|---|
| `373-374` | ambil semua baris `library` milik user. |
| `375` | `ur` = hanya yang **sudah dirating** (`if r["rating"]`). |
| `376` | `owned` = semua game di library (termasuk yang belum dirating). |
| `377-379` | ambil demografis user dari `user_demographics`. |
| `380` | `demo` = tuple, atau `None` kalau belum diisi. |

Contoh nyata (user 17): `ur = {275850: 5, 49520: 4, 107410: 4, 945360: 4,
1172620: 4, 108600: 4}`, `owned = {275850, 49520, ...}`, `demo = ('18-24',
'Male', 'Indonesia')`.

---

## 4. Route home (`app/main.py:201-229`)

```python
# main.py:201-222
@app.get("/")
def home(request: Request, q: str = "", tag: str = "", page: int = 1,
         user=Depends(current_user), conn=Depends(db)):
    ur, owned, demo = get_user_data(conn, user["user_id"])
    if demo is None and not owned:
        return RedirectResponse("/onboarding", status_code=303)

    rec = request.app.state.rec
    mask = np.ones(len(rec.games), dtype=bool)
    if q:
        mask &= rec.games["title"].str.contains(
            q, case=False, regex=False).to_numpy()
    if tag:
        mask &= rec.games["tags"].fillna("").apply(
            lambda s: tag in s.split("|")).to_numpy()
    pos = [i for i in request.app.state.pop_order if mask[i]]
    pages = max(1, -(-len(pos) // PER_PAGE))
    page = min(max(page, 1), pages)
    ids = [int(rec.gids[i])
           for i in pos[(page - 1) * PER_PAGE: page * PER_PAGE]]

    rec_ids = rec.recommend_for(ur, demo, owned, k=12, mode="hybrid")
```

| Baris | Penjelasan |
|---|---|
| `204` | ambil data user: `ur`, `owned`, `demo`. |
| `205-206` | belum punya demografis **dan** library kosong → ke onboarding. |
| `208` | ambil model dari `app.state.rec`. |
| `209-216` | filter katalog: `q` (cari judul), `tag` (genre), lalu urut `pop_order`. |
| `217-220` | pagination 24 per halaman. |
| `222` | **panggil rekomendasi hybrid**: `recommend_for(ur, demo, owned, k=12, mode="hybrid")`. |

```python
# main.py:223-229
    return render(request, "home.html", {
        "user": user,
        "games": fetch_games(conn, ids),
        "recommended": fetch_games(conn, rec_ids),
        "owned_ids": sorted(owned),
        "q": q, "tag": tag, "page": page, "pages": pages, "total": len(pos),
        "genres": request.app.state.genres})
```

`fetch_games` (`main.py:92-108`) mengambil metadata game untuk daftar id
(judul, gambar, tags, dll). `recommended` inilah yang dirender di
`home.html:6-11` sebagai **"Recommended for You"**.

---

## 5. Route detail (`app/main.py:232-244`)

```python
# main.py:232-244
@app.get("/game/{game_id}")
def detail(game_id: int, request: Request, user=Depends(current_user), conn=Depends(db)):
    g = fetch_games(conn, [game_id], full=True)
    if not g:
        raise HTTPException(404, "Game tidak ditemukan")
    rec = request.app.state.rec
    similar = fetch_games(conn, rec.similar_games(
        game_id, 6)) if game_id in rec.idx else []
    row = conn.execute("SELECT rating FROM library WHERE user_id=? AND game_id=?",
                       (user["user_id"], game_id)).fetchone()
    return render(request, "detail.html", {
        "user": user, "game": g[0], "similar": similar,
        "in_library": row is not None, "my_rating": row["rating"] if row else None})
```

| Baris | Penjelasan |
|---|---|
| `234-236` | ambil game; kalau tidak ada → 404. |
| `237` | model dari `app.state.rec`. |
| `238-239` | **"Game Serupa"** = `similar_games(game_id, 6)` (item-based CF). |
| `240-241` | cek apakah game ada di library user (untuk tombol Add/Remove). |
| `242-244` | render `detail.html` (bagian "Game Serupa" di `detail.html:48-53`). |

`{game_id}` di path → parameter `game_id: int` dikonversi otomatis oleh FastAPI.

---

## 6. Alur login → onboarding → home

```
POST /register  (main.py:117-134)  → hash password → INSERT users → session["user_id"] → 303 /onboarding
GET  /onboarding (main.py:163-172) → form: age_group, gender, country
POST /onboarding (main.py:175-197) → validasi → INSERT/UPDATE user_demographics → 303 /
GET  /           (main.py:201-229) → recommend_for(...) → home.html
```

Validasi onboarding (`main.py:180-183`): nilai harus ada di `AGE_GROUPS`,
`GENDERS`, `COUNTRIES` (dari `recommender_hybrid.py:32-34`). Kalau tidak valid
→ 400 (`main.py:184-189`).

---

## 7. Tabel arti variabel

| Nama | Tipe | Isi | Contoh nyata |
|---|---|---|---|
| `ur` | dict | rating user | `{275850: 5, ...}` |
| `owned` | set | game milik user | `{275850, 49520, ...}` |
| `demo` | tuple/None | atribut demografis | `('18-24','Male','Indonesia')` |
| `w_demo, w_ib, w_svd` | float | bobot hybrid | `0.15, 0.70, 0.15` |
| `score` | ndarray (1994,) | skor akhir semua game | Fallout 4 = 0.258 |
| `rec_ids` | list[int] | 12 game_id hasil | `[377160, ...]` |
| `rec` | HybridRecommender | model | `app.state.rec` |
| `mask` | ndarray bool | filter katalog | — |
| `pos` | list[int] | posisi game lolos filter | — |
| `ids` | list[int] | game_id katalog halaman ini | — |
| `similar` | list[dict] | 6 game serupa | No Man's Sky → Elite Dangerous, ... |

---

## 8. Kasus tepi di route

- **Belum onboarding & library kosong** → redirect `/onboarding` (`205-206`).
- **`q`/`tag` tidak cocok** → `pos` kosong → `total=0`, halaman tetap tampil.
- **`page` di luar rentang** → dijepit `min(max(page, 1), pages)` (`218`).
- **Game tidak ada** → 404 (`235-236`).
- **`game_id` bukan angka** → FastAPI otomatis 422.
- **Game belum ada di `rec.idx`** → `similar = []` (`239`).
- **POST `/library/*` tanpa login** → 401 JSON; GET tanpa login → 303 `/login`
  (`main.py:56-60`).

---

## 9. Inti sarinya

1. Bobot hybrid adaptif: `0 rating → (1,0,0)`, `1–4 → (0.6,0.25,0.15)`,
   `≥5 → (0.15,0.70,0.15)` (`_hybrid_weights`).
2. `recommend_for` = jumlah berbobot `demo + ib + svd`, tambah `0.02·quality`,
   buang game `owned`, urutkan, ambil top-k.
3. `get_user_data` mengembalikan `(ur, owned, demo)` — rating, milik, demografis.
4. Home memanggil `recommend_for(..., k=12, mode="hybrid")` → "Recommended for You".
5. Detail memanggil `similar_games(game_id, 6)` → "Game Serupa".
6. `BETA` hanya di mode `ib`/`svd`; di hybrid tie-breakernya `GAMMA`.

---

## 10. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kenapa bobot berubah sesuai jumlah rating?" | Semakin banyak rating, semakin bisa dipercaya collaborative; user baru lebih cocok demographic. |
| "Bagaimana `owned` dikeluarkan?" | Skornya di-set `-inf` sebelum `argsort` (`recommender_hybrid.py:343-346`). |
| "Apa fungsi `GAMMA × quality`?" | Tie-breaker kecil agar game dengan ulasan lebih baik menang saat skor dekat. |
| "Dari mana `ur`, `owned`, `demo`?" | `get_user_data` — query `library` + `user_demographics`. |
| "Kenapa `q`/`tag` tidak mempengaruhi rekomendasi?" | Filter itu hanya untuk **katalog**; rekomendasi tetap dihitung dari `recommend_for`. |
| "Kalau `page` kebesaran?" | Dijepit ke halaman terakhir (`main.py:218`). |
