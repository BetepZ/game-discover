# 03 — Startup & State Aplikasi

**Pertanyaan inti:** *Kapan model rekomendasi dibangun, dan variabel ini hidup
di mana?*

> Sebelum: [02 — Lapisan Data](02-lapisan-data.md). Sesudah: [04 — Representasi Data](04-representasi-data.md).

---

## 1. `lifespan`: kode yang jalan sekali saat server menyala

```python
# main.py:25-38
@asynccontextmanager
async def lifespan(app):
    init_db()
    rec = load_recommender()
    app.state.rec = rec
    app.state.pop_order = np.argsort(-rec.pop).tolist()
    counts = {}
    for s in rec.games["tags"].fillna(""):
        for t in s.split("|"):
            if t:
                counts[t] = counts.get(t, 0) + 1
    app.state.genres = [t for t, _ in sorted(
        counts.items(), key=lambda x: -x[1])[:N_GENRES]]
    yield
```

Daftar di `main.py:41`:

```python
app = FastAPI(title="Game Discover", lifespan=lifespan)
```

**Cara membacanya:**

| Baris | Apa yang terjadi |
|---|---|
| `25-26` | `lifespan` adalah fungsi async yang dibungkus `@asynccontextmanager`. |
| `27` | `init_db()` — buat 6 tabel bila belum ada (dokumen 02). |
| `28` | `load_recommender()` — baca 5 tabel, bangun objek `HybridRecommender`. |
| `29` | Simpan model ke `app.state.rec` — "lemari gudang" milik aplikasi. |
| `30` | Simpan urutan popularitas (`pop_order`) — dipakai katalog di home. |
| `31-37` | Hitung 30 genre terbanyak dari tags → `app.state.genres`. |
| `38` | `yield` — **titik di mana server mulai melayani request**. Kode sebelum `yield` jalan sekali saat start. |

**Analogi:** `lifespan` itu "membuka warung": nyalakan kompor (`init_db`),
siapkan semua bahan (`load_recommender`), taruh di lemari gudang
(`app.state`), baru `yield` = "warung buka".

> **KOREKSI umum:** banyak pemula mengira `lifespan` dijalankan tiap request.
> **Bukan.** Hanya sekali saat server start (dan sekali saat shutdown di
> bagian setelah `yield` — di sini tidak ada kode setelah `yield`).

---

## 2. `load_recommender()`: menghubungkan DB ke model

```python
# recommender_hybrid.py:352-368
def load_recommender():
    from app.database import get_conn
    with get_conn() as conn:
        games = pd.read_sql(
            "SELECT game_id, title, tags, positive_ratio FROM games", conn)
        seed = pd.read_sql(
            "SELECT user_id, game_id, rating FROM seed_ratings", conn)
        lib = pd.read_sql(
            "SELECT user_id, game_id, rating FROM library WHERE rating IS NOT NULL", conn)
        seed_demo = pd.read_sql(
            "SELECT user_id, age_group, gender, country FROM seed_demographics", conn)
        user_demo = pd.read_sql(
            "SELECT user_id, age_group, gender, country FROM user_demographics", conn)

    lib["user_id"] = -lib["user_id"]  # hindari bentrok id dengan user dataset
    ratings = pd.concat([seed, lib], ignore_index=True)
    return HybridRecommender(games, ratings, seed_demo, user_demo)
```

| Baris | Penjelasan |
|---|---|
| `355-356` | `pd.read_sql` → DataFrame `games` (1.994 baris). |
| `357-358` | `seed` = 52.293 rating dataset. |
| `359-360` | `lib` = rating user web (`rating IS NOT NULL` → hanya yang sudah diberi bintang). |
| `361-364` | dua tabel demografis. |
| `366` | **id user web dinegasikan** supaya tidak bentrok dengan id user dataset (user web id 17 → −17). |
| `367` | `pd.concat` menggabungkan rating dataset + rating web jadi satu DataFrame. |
| `368` | `HybridRecommender(...)` — semua pra-perhitungan terjadi di `__init__` (dokumen 04). |

**Kenapa `lib["user_id"] = -lib["user_id"]`?** User dataset punya id 0,
200, 800, ... hingga 14.298.600. User web punya id kecil (4, 8, 9, 10, 17).
Bisa saja angka itu sama dengan id dataset → dua user berbeda dianggap satu.
Dengan dinegasikan, id web selalu negatif dan tidak mungkin bentrok.

---

## 3. Konsep framework yang membingungkan

### a. Dekorator `@app.get("/")`

```python
@app.get("/")                 # main.py:201
def home(request: Request, ...):
```

**Analogi:** menempelkan label di pintu: *"kalau ada tamu datang ke pintu `/`,
panggil fungsi `home`"*. Dekorator tidak memanggil fungsinya; ia **mendaftarkan**
fungsi itu ke aplikasi.

### b. Dependency Injection `Depends(...)`

```python
def home(..., user=Depends(current_user), conn=Depends(db)):   # main.py:202-203
```

**Analogi:** sebelum masuk ke fungsi, FastAPI menjalankan `current_user` dan
`db` dulu, lalu **menyerahkan hasilnya** ke parameter `user` dan `conn`.

- `db()` (`main.py:63-68`) membuka koneksi SQLite, `yield conn`, lalu menutup
  koneksi setelah request selesai (`finally: conn.close()`).
- `current_user()` (`main.py:71-82`) membaca `request.session["user_id"]`,
  query tabel `users`; kalau tidak ada → `raise NotAuthenticated()`, yang
  ditangani `_not_auth` (`main.py:56-60`): POST `/library/*` → JSON 401,
  selain itu → redirect `/login` 303.

### c. `app.state` — "lemari gudang" aplikasi

```python
app.state.rec = rec                       # main.py:29  (ditulis saat startup)
rec = request.app.state.rec               # main.py:208 (dibaca per request)
```

`app.state` adalah objek milik aplikasi (satu untuk semua request). Karena
ditulis sekali saat startup dan dibaca per request, ia **menggantikan** variabel
global yang dibangun ulang tiap request. Ini yang membuat request cepat.

### d. Variabel lokal vs atribut objek vs state aplikasi

| Tempat | Hidup di mana | Contoh |
|---|---|---|
| **Variabel lokal** | hanya di dalam fungsi, hilang saat fungsi selesai | `rec_ids` di `home()` (`main.py:222`) |
| **Atribut objek** (`self.x`) | selama objek itu hidup | `self.pop`, `self.item_sim` di `HybridRecommender` |
| **State aplikasi** (`app.state.x`) | selama aplikasi hidup | `app.state.rec`, `app.state.pop_order` |

> **KOREKSI umum:** `rec_ids` **tidak** disimpan di mana pun — ia variabel
> lokal yang dipakai sekali untuk mengisi context template. Yang tersimpan
> jangka panjang hanyalah objek `rec` di `app.state`.

---

## 4. Tabel arti variabel (contoh nyata)

| Nama | Tipe | Hidup di | Contoh nyata |
|---|---|---|---|
| `app` | `FastAPI` | global modul | aplikasi utama |
| `rec` | `HybridRecommender` | `app.state.rec` | model lengkap |
| `pop_order` | `list[int]` | `app.state.pop_order` | urutan indeks game berdasarkan `pop` |
| `genres` | `list[str]` | `app.state.genres` | 30 genre terbanyak |
| `all_tags` | `list[dict]` | `app.state.all_tags` (lazy, `main.py:296-307`) | semua tag + jumlah |
| `games` | DataFrame | argumen `HybridRecommender` | 1.994 baris |
| `seed` | DataFrame | lokal di `load_recommender` | 52.293 baris |
| `lib` | DataFrame | lokal di `load_recommender` | 16 baris |
| `ratings` | DataFrame | argumen `HybridRecommender` | `seed` + `lib` (user_id web negatif) |
| `conn` | `sqlite3.Connection` | per request (`db()`) | — |
| `user` | `dict` | per request (`current_user`) | `{'user_id': 17, 'username': 'demo_hybrid', ...}` |

---

## 5. Kasus tepi di startup

- **Tabel belum ada** → `init_db()` membuatnya (`main.py:27`).
- **DB kosong / tidak ada data** → `load_recommender` mengembalikan DataFrame
  kosong; `HybridRecommender.__init__` punya penjagaan `if len(rv) == 0`
  (`recommender_hybrid.py:76-77`).
- **`svds` gagal** (data terlalu sedikit) → `try/except` di
  `recommender_hybrid.py:109-117`; faktor tetap nol.
- **`all_tags`** dihitung **lazy** (baru saat pertama dipakai template
  `nav_tags`, `main.py:296-307`), bukan di startup.

---

## 6. Inti sarinya

1. `lifespan` (`main.py:25-38`) jalan **sekali** saat start: `init_db()` →
   `load_recommender()` → simpan ke `app.state`.
2. `load_recommender()` membaca 5 tabel, menggabungkan `seed_ratings` + `library`
   (id user web dinegasikan agar tidak bentrok), lalu membangun
   `HybridRecommender`.
3. `app.state` = lemari gudang aplikasi; `app.state.rec` dipakai semua route.
4. Variabel lokal hilang setelah fungsi selesai; atribut objek (`self.x`) hidup
   selama objek; `app.state` hidup selama aplikasi.
5. `@app.get` = mendaftarkan route; `Depends` = FastAPI menyiapkan `user` dan
   `conn` sebelum fungsi jalan.

---

## 7. Kemungkinan pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|---|---|
| "Kapan `load_recommender` dipanggil?" | Sekali, di `lifespan` saat startup (`main.py:28`). |
| "Kenapa model tidak dibangun tiap request?" | Mahal (SVD, matriks 1994×1994). Dibangun sekali, disimpan di `app.state.rec`. |
| "Apa itu `Depends`?" | Dependency injection FastAPI: `db()` menyediakan koneksi, `current_user()` menyediakan user yang login. |
| "Apa bedanya `self.` dan `app.state`?" | `self.` milik satu objek (`rec`); `app.state` milik aplikasi. |
| "Kenapa `user_id` web dinegasikan?" | Supaya tidak bentrok dengan `user_id` dataset saat digabung di satu matriks rating. |
| "Kenapa `conn` ditutup setelah request?" | `db()` memakai `yield` + `finally: conn.close()` — koneksi selalu dibersihkan. |
