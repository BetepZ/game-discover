# 08 — Kasus Tepi & Penanganan Error

**Pertanyaan inti:** *Apa yang terjadi kalau data kosong, user baru, game tidak
ada, atau input salah?*

> Sebelum: [07 — Hybrid & Route](07-hybrid-dan-route.md). Sesudah: [09 — Evaluasi & Keterbatasan](09-evaluasi-dan-keterbatasan.md).

---

## 1. Cold start (user tanpa rating)

User baru yang **belum punya rating** → `len(ur) = 0` → `_hybrid_weights(0)` =
`(1.0, 0.0, 0.0)` (`recommender_hybrid.py:56-57`) → skor 100% demographic.

- `_ib_scores({})` → vektor nol (`recommender_hybrid.py:228-229`).
- `_svd_scores({}, uid=None)` → fallback `self.pop` (`recommender_hybrid.py:302-303`),
  tapi bobotnya 0 di hybrid jadi tidak berpengaruh.
- Hasil: "Recommended for You" = hasil `_demo_scores(demo)` + `0.02·quality`.

Contoh nyata (demo `18-24, Male, Indonesia`): No Man's Sky 1.015, Borderlands 2
0.807, Arma 3 0.751, ...

**Jika user belum mengisi demografis** (`demo = None`):
`_demo_scores` mengembalikan `self.pop` (popularitas) — `recommender_hybrid.py:189-190`.
Jadi user tanpa demografis tetap mendapat rekomendasi (populer), bukan error.

**Jika demografis belum ada DAN library kosong** → `home` redirect ke
`/onboarding` (`main.py:205-206`).

---

## 2. Game belum punya rating

- Di `similar_games`: `item_norms[i] <= 0` → fallback popularitas
  (`recommender_hybrid.py:257-265`).
- Di `item_sim`: baris game tanpa rating bernilai nol (karena `co`-nya 0),
  jadi tidak pernah menang.
- Di `_seg_scores`: game yang tidak punya data segmen → skor 0.

---

## 3. Data rating kosong / terlalu sedikit

```python
# recommender_hybrid.py:76-77
if len(r) == 0:
    r = pd.DataFrame({"user_id": [], "game_id": [], "rating": []})
```

- `global_mean` = 3.0 kalau tidak ada rating (`recommender_hybrid.py:92`).
- `svds` dibungkus `try/except` (`recommender_hybrid.py:109-117`): gagal →
  faktor tetap nol, tidak crash.
- `max(..., 1e-9)` di pembagian popularitas (`recommender_hybrid.py:89`) dan
  `norms` (`recommender_hybrid.py:127`) mencegah bagi nol.
- `np.maximum(cnt_u, 1)` (`recommender_hybrid.py:96`) mencegah mean user
  tanpa rating bagi nol.

---

## 4. Rating 1–2 atau semua bobot nol

```python
# recommender_hybrid.py:240-242
w = np.maximum(np.asarray(vals, dtype=np.float32) - 2.0, 0.0)
if w.sum() <= 0:
    w = np.ones_like(w)
```

- Rating 1–2 → bobot 0 (tidak mendorong rekomendasi).
- Kalau **semua** rating user 1–2 → `w.sum() == 0` → bobot diganti 1 semua
  supaya sinyal tidak hilang total.
- Di demographic, `(rating−2)+` juga 0 untuk rating 1–2
  (`recommender_hybrid.py:163`).

---

## 5. Game owned / rated tidak boleh muncul

```python
# recommender_hybrid.py:324-325
ur = ur or {}
owned = set(owned or ()) | set(ur)
```
```python
# recommender_hybrid.py:343-346
for g in owned:
    i = self.idx.get(int(g))
    if i is not None:
        score[i] = -np.inf
```

Game yang sudah dimiliki **atau** sudah dirating diberi `-inf` sebelum
`argsort` → tidak mungkin terpilih. `self.idx.get(...)` memastikan `game_id`
yang tidak dikenal tidak error.

---

## 6. Error HTTP di route

| Kondisi | Respon | Lokasi |
|---|---|---|
| Game tidak ada di katalog | 404 `"Game tidak ditemukan"` | `main.py:234-236` |
| `game_id` di `/game/{game_id}` bukan angka | 422 otomatis FastAPI | — |
| Onboarding: umur/gender/negara tidak valid | 400 + pesan `"Pilih kelompok umur, gender, dan negara."` | `main.py:180-189` |
| Register: username tidak valid / password < 6 / username terpakai | 400 | `main.py:122-129` |
| Login salah | 401 | `main.py:147-148` |
| POST `/library/*` tanpa login | 401 JSON `{"ok": false, "error": "unauthorized"}` | `main.py:56-60` |
| GET halaman tanpa login | 303 ke `/login` | `main.py:56-60` |
| Add game yang tidak ada | 404 JSON | `main.py:265-266` |
| Rate di luar 1–5 | 400 JSON | `main.py:276-277` |
| Rate game yang belum di library | 404 JSON `"Tambahkan ke library dulu"` | `main.py:281-282` |
| Remove game yang tidak ada di library | 404 JSON | `main.py:291-292` |

---

## 7. Error saat load data

| Kondisi | Penanganan |
|---|---|
| `library` tanpa rating | `WHERE rating IS NOT NULL` (`recommender_hybrid.py:360`) |
| Rating dengan `game_id` di luar katalog | disaring `r["game_id"].isin(self.idx)` (`recommender_hybrid.py:75`) |
| Duplikat `(user, game)` | `drop_duplicates` (`recommender_hybrid.py:74`) |
| `seed_demographics` kosong | `if seed_demo is not None and len(seed_demo)` (`recommender_hybrid.py:145`) |
| User tanpa demografis di `demo_map` | `lookup` → `(None, None, None)` (`recommender_hybrid.py:155`) |

---

## 8. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Isi | Contoh |
|---|---|---|---|
| `demo` | `None` | belum onboarding | `None` |
| `ur` | `{}` | user baru tanpa rating | `{}` |
| `item_norms[i]` | float | 0 untuk game tanpa rating | — |
| `hit` | int | jumlah game yang punya data segmen | — |
| `valid` | bool | hasil validasi form onboarding | `True`/`False` |
| `err` | str/None | pesan error register | `"Username sudah dipakai."` |
| `rowcount` | int | jumlah baris ter-update/hapus | `0` → 404 |

---

## 9. Inti sarinya

1. Cold start (0 rating) → 100% demographic; tanpa demografis → fallback
   popularitas.
2. Game tanpa rating → `similar_games` fallback popularitas; skor 0 di
   segmen/item_sim.
3. Data kosong dilindungi: DataFrame kosong, `try/except` svds, `1e-9`,
   `np.maximum(..., 1)`.
4. Rating 1–2 bobot 0; kalau semua bobot nol → diganti 1 semua.
5. Game owned diberi `-inf` sebelum `argsort`.
6. Error route dibedakan: 404 (tidak ada), 400 (input salah), 401 (belum
   login di JSON), 303 (redirect login).

---

## 10. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Apa yang terjadi pada user yang baru daftar dan belum rating?" | Cold start: 100% demographic; kalau belum isi demografis, redirect onboarding. |
| "Bagaimana jika user tidak mengisi demografis?" | Fallback popularitas (`_demo_scores` → `self.pop`). |
| "Bagaimana mencegah game yang sudah dimiliki muncul lagi?" | Skor di-set `-inf` sebelum diurutkan. |
| "Kalau data rating kosong, apakah error?" | Tidak — DataFrame kosong, `global_mean=3.0`, SVD dilewati. |
| "Kenapa POST library tanpa login dapat 401 JSON, bukan redirect?" | Karena dipanggil JS `fetch`; `_not_auth` membedakan POST `/library` (JSON) vs halaman (redirect). |
| "Bagaimana jika game di URL tidak ada?" | `HTTPException(404, "Game tidak ditemukan")`. |

---

## 11. KOREKSI umum

> **KOREKSI:** "cold start" di proyek ini **hanya untuk user** (belum punya
> rating). Untuk game yang belum punya rating, penanganannya berbeda: di
> `similar_games` fallback ke popularitas, di `item_sim` barisnya bernilai nol.
> Jangan menyebut keduanya dengan istilah yang sama saat presentasi.
