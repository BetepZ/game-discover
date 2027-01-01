# 09 — Pengujian, Evaluasi & Keterbatasan

**Pertanyaan inti:** *Bagaimana membuktikan sistem ini bekerja, dan di mana
kelemahannya?*

> Sebelum: [08 — Kasus Tepi](08-kasus-tepi.md). Sesudah: [10 — Glosarium & Rumus](10-glosarium-dan-rumus.md).

---

## 1. Protokol evaluasi offline (`scripts/evaluate.py`)

```python
# scripts/evaluate.py:26-27
K, TEST_USERS, HOLDOUT = 10, 300, 0.2
SEED = 42
```

| Tahap | Kode | Penjelasan |
|---|---|---|
| Pilih user uji | `evaluate.py:56-59` | 300 user dengan **minimal 10 rating**, acak seed 42. |
| Sembunyikan rating | `evaluate.py:61-66` | tiap user: 20% rating dijadikan test (minimal 2), sisanya train. |
| Bangun model | `evaluate.py:80` | `HybridRecommender(games, train, demo, None)` — **hanya dari train** (bukan seluruh seed_ratings). |
| Hitung skor | `evaluate.py:118-121` | untuk tiap user: `recommend_for(ur, demo_u, k=10, mode=m)`. |
| Rating relevan | `evaluate.py:110` | rating test ≥ 4. |
| Metrik | `evaluate.py:121` | Precision = hit/10; Recall = hit/len(relevan). |

### Leave-one-out untuk demographic

```python
# scripts/evaluate.py:89-103
def loo_tables(u):
    """Agregat segmen tanpa kontribusi user u (leave-one-out)."""
    sub = train[train["user_id"] == u]
    out = {}
    for col, tbl in full_tables.items():
        t = dict(tbl)
        for row in sub.itertuples(index=False):
            key = (getattr(row, col), int(row.game_id))
            w = t.get(key, 0.0) - max(float(row.rating) - 2.0, 0.0)
            ...
```

Saat menilai user `u`, kontribusi `u` dikeluarkan dulu dari agregat segmennya
(`evaluate.py:114-115`) agar skor demographic tidak "melihat" rating `u`
sendiri (mencegah **data leakage**). Setelah selesai, tabel dikembalikan
(`evaluate.py:123`).

**Cara membaca Precision@10 & Recall@10:**

- Precision@10 = berapa dari 10 rekomendasi yang relevan (rating ≥4).
- Recall@10 = berapa bagian dari semua item relevan yang berhasil ditemukan.

---

## 2. Hasil evaluasi (5 mode)

| Metode | Precision@10 | Recall@10 |
|---|---|---|
| Popularitas (baseline) | 0.0169 | 0.0608 |
| Demographic | 0.0248 | 0.0960 |
| Item-based CF | 0.0345 | 0.1280 |
| Model-based SVD | 0.0107 | 0.0474 |
| **Hybrid** | **0.0366** | **0.1410** |

Cara membaca:
- **Hybrid tertinggi** → penggabungan berbobot memang membantu.
- **Item-based CF** penyumbang terkuat; **demographic** mengalahkan baseline
  popularitas; **SVD** paling lemah (data sangat sparse).
- Angka kecil (~3,7% precision) wajar karena data rating sangat jarang
  (median 7 rating/user) dan relevansi diukur ketat.

---

## 3. Bobot hybrid dipilih lewat validasi

Bobot `W_FEW` / `W_RICH` (`recommender_hybrid.py:45-47`) dipilih dari **split
validasi terpisah** (dari data train, bukan data test), sehingga tidak overfit
ke data uji. Komentar di `recommender_hybrid.py:42-44` menjelaskan ini.

---

## 4. Skrip verifikasi otomatis

### `scripts/verifikasi_hybrid.py` — uji invarian (read-only)

| Cek | Baris |
|---|---|
| Model & data tetap utuh (file penting masih ada) | `36-39` |
| Semua mode mengembalikan 10 item unik | `46-49` |
| Game owned/rated dikeluarkan | `55-57` |
| Cold start tetap dapat rekomendasi | `60-63` |
| Tanpa demografis → fallback popularitas | `66-69` |
| `similar_games` 6 item, bukan game itu sendiri | `72-75` |
| Jumlah baris tabel DB tidak berubah | `78-81` |

### `scripts/smoke_ui.py` — uji end-to-end via `TestClient`

Alur: register → onboarding demografis → home ("Recommended for You") →
detail ("Game Serupa") → add/rate → library → static. Lalu menghapus user
tester-nya sendiri.

### `scripts/demo.py` — contoh keluaran

Cold start (`demo`) vs fallback popularitas vs Game Serupa.

---

## 5. Keterbatasan (penting untuk jujur saat presentasi)

- **Data rating sparse**: 52.293 rating dari 5000×1994 sel → kepadatan 0,52%;
  median 7 rating/user. Semua metode kolaboratif lemah di sini.
- **Data demografis dummy sintetis** (KMeans → segmen), sengaja dikorelasikan
  dengan selera. Jadi hasil `demo`/`hybrid` membuktikan **alurnya bekerja**,
  bukan akurasi data nyata.
- **Model dibangun saat startup**: rating baru dari web langsung dipakai untuk
  user itu (`ur`), tetapi tidak mengubah `item_sim`/SVD untuk user lain sampai
  restart.
- **Bobot hybrid** dipilih dari satu split validasi (seed 42), belum
  cross-validation.
- **Rating dataset** diturunkan dari jam main & rekomendasi (bukan rating
  eksplisit) — dijelaskan di README.

---

## 6. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Isi | Contoh |
|---|---|---|---|
| `K` | int | jumlah rekomendasi yang dinilai | `10` |
| `TEST_USERS` | int | jumlah user uji | `300` |
| `HOLDOUT` | float | porsi rating disembunyikan | `0.2` |
| `SEED` | int | seed acak | `42` |
| `train`, `test` | DataFrame | rating latih / uji | `51322` / `971` baris |
| `tr`, `te` | dict | `{user: {game: rating}}` | — |
| `rel` | set | item relevan (rating ≥4) | — |
| `hit` | int | jumlah rekomendasi yang relevan | — |
| `res` | dict | daftar (precision, recall) per mode | — |

---

## 7. Inti sarinya

1. Evaluasi: 300 user uji (min ≥10 rating), holdout 20%, seed 42, relevan
   rating ≥4, K=10; model dari train saja.
2. Demographic memakai leave-one-out agar tidak bocor.
3. Hasil: **hybrid terbaik** (P@10 0.0366, R@10 0.1410), item-based kuat,
   demographic di atas baseline, SVD lemah.
4. `verifikasi_hybrid.py` menguji invarian; `smoke_ui.py` menguji alur web.
5. Keterbatasan utama: data sparse, demografis dummy, model statis saat
   startup.

---

## 8. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kenapa Precision@10 kecil?" | Data sangat sparse (median 7 rating/user) dan relevansi ketat (rating ≥4). |
| "Kenapa hybrid bisa lebih baik?" | Menggabungkan sinyal yang berbeda: demographic untuk user baru, CF untuk user berpengalaman. |
| "Apa itu leave-one-out?" | Saat menilai user, kontribusinya dikeluarkan dari agregat segmen agar tidak bocor. |
| "Apakah bobot hybrid di-tune di data test?" | Tidak — dipilih dari split validasi terpisah. |
| "Kenapa SVD lemah?" | Data terlalu sparse untuk faktor laten 16; sinyal co-occurrence lebih kuat. |
| "Bagaimana memastikan DB tidak berubah saat verifikasi?" | `verifikasi_hybrid.py` membandingkan jumlah baris tabel sebelum & sesudah. |

---

## 9. KOREKSI umum

> **KOREKSI:** angka evaluasi kecil **bukan berarti sistem gagal**. Metriknya
> mengukur kecocokan dengan rating yang disembunyikan (relevan = rating ≥4)
> pada data yang sangat sparse. Yang penting adalah **perbandingan antar
> metode** (hybrid > item-based > demographic > baseline > SVD) dengan
> protokol yang sama.
