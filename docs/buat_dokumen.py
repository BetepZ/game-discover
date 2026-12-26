"""Bangun dokumen HTML + PDF alur logika sistem rekomendasi hybrid.

- Membaca potongan kode langsung dari file (dengan nomor baris) supaya selalu sinkron.
- Menyisipkan screenshot di docs/img/ (hasil docs/screenshot.mjs).
- HTML: docs/alur-logika-rekomendasi.html
- PDF : docs/alur-logika-rekomendasi.pdf (render via Playwright Chromium)

Jalankan dari root proyek setelah server & screenshot dibuat:
    python docs/buat_dokumen.py
"""
import html
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
IMG = DOCS / "img"

REC_FILE = ROOT / "app" / "recommender_hybrid.py"
MAIN_FILE = ROOT / "app" / "main.py"


def lines_of(path):
    return path.read_text(encoding="utf-8").splitlines()


REC = lines_of(REC_FILE)
MAIN = lines_of(MAIN_FILE)


def excerpt(path_lines, start, end, title=""):
    """Potongan kode bernomor baris (1-based, inklusif)."""
    code = "\n".join(path_lines[start - 1:end])
    esc = html.escape(code)
    label = f"<figcaption>{html.escape(title)}</figcaption>" if title else ""
    return (
        f"<figure class='code'>{label}<pre><code>{esc}</code></pre>"
        f"<div class='lines'>baris {start}–{end}</div></figure>"
    )


def img(name, caption):
    p = IMG / name
    if not p.exists():
        return f"<p class='missing'>[gambar {name} belum ada]</p>"
    return (
        f"<figure class='shot'><img src='img/{name}' alt='{html.escape(caption)}'>"
        f"<figcaption>{html.escape(caption)}</figcaption></figure>"
    )


def table(headers, rows):
    th = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    trs = []
    for r in rows:
        tds = "".join(f"<td>{c}</td>" for c in r)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


# ---------------------------------------------------------------------------
# Konten
# ---------------------------------------------------------------------------
body = []

body.append("""
<header class="cover">
  <div class="kicker">Tugas Sistem Rekomendasi</div>
  <h1>Game Discover</h1>
  <h2>Alur Logika Sistem Rekomendasi Hybrid</h2>
  <p class="sub">Demographic Filtering + Collaborative Filtering (Item-based &amp; Model-based SVD)</p>
  <p class="meta">Dokumen pendamping penjelasan &mdash; dari data, perhitungan skor, sampai tampilan halaman.</p>
</header>
""")

# --- Tujuan & gambaran besar ---
body.append("""
<h2 id="pendahuluan">1. Tujuan Dokumen &amp; Gambaran Besar</h2>
<p>Dokumen ini menjelaskan <strong>logika</strong> sistem rekomendasi pada proyek
Game Discover dari awal sampai akhir: data apa yang masuk, perhitungan apa yang
terjadi, dan bagaimana hasilnya muncul di halaman. Fokusnya adalah
<em>alur logika dan baris kode</em>, bukan kualitas data nyatanya.</p>
<p>Secara garis besar, sistem memakai pendekatan <strong>hybrid</strong> yang
menggabungkan tiga komponen:</p>
<ol>
  <li><strong>Demographic Filtering</strong> &mdash; menebak selera dari atribut
    user (kelompok umur, gender, negara). Dipakai terutama saat user baru
    (<em>cold start</em>, belum punya rating).</li>
  <li><strong>Item-based Collaborative Filtering</strong> &mdash; menebak selera
    dari kemiripan antar-game berdasarkan pola rating bersama. Juga dipakai untuk
    bagian <em>"Game Serupa"</em> di halaman detail.</li>
  <li><strong>Model-based Collaborative Filtering (SVD)</strong> &mdash;
    menangkap pola laten global dari matriks rating.</li>
</ol>
<p>Ketiga skor digabung dengan <strong>bobot adaptif</strong> yang berubah
sesuai banyaknya rating yang sudah diberikan user: makin banyak rating, makin
dominan sinyal collaborative.</p>

<div class="callout">
  <strong>Catatan penting tentang kode lama.</strong>
  Kode <em>content-based</em> (TF-IDF pada tags) tidak dihapus. Itu masih tersimpan
  di <code>app/recommender.py</code> dan salinannya di folder <code>backup_cb/</code>
  sebagai referensi. Sistem yang berjalan sekarang memakai
  <code>app/recommender_hybrid.py</code>.
</div>

<h3>Peta file yang terlibat</h3>
""")

body.append(table(
    ["File", "Peran dalam alur"],
    [
        ["<code>app/database.py</code>", "Skema tabel SQLite: <code>games</code>, <code>users</code>, <code>library</code>, <code>seed_ratings</code>, <code>seed_demographics</code>, <code>user_demographics</code>."],
        ["<code>data/processed/demographics.csv</code>", "Data demografis dummy untuk 5.000 user dataset (seed)."],
        ["<code>scripts/generate_demographics.py</code>", "Membuat data demografis dummy: KMeans pada pola rating, lalu tiap cluster dipetakan ke satu segmen (umur, gender, negara)."],
        ["<code>scripts/seed_demographics.py</code>", "Mengisi tabel <code>seed_demographics</code> secara aditif dari CSV."],
        ["<code>app/recommender_hybrid.py</code>", "Inti perhitungan: Demographic, Item-based CF, SVD, Hybrid, <code>similar_games</code>."],
        ["<code>app/main.py</code>", "Route web: onboarding demografis, home (memanggil <code>recommend_for</code>), detail (memanggil <code>similar_games</code>), library."],
        ["<code>app/templates/</code>", "Tampilan Jinja2: <code>onboarding.html</code>, <code>home.html</code>, <code>detail.html</code>, <code>library.html</code>."],
        ["<code>scripts/evaluate.py</code>", "Evaluasi offline Precision@10 dan Recall@10 untuk 5 mode."],
    ]))

# --- Alur dari awal sampai akhir ---
body.append("""
<h2 id="alur">2. Alur Logika dari Awal sampai Akhir</h2>
<p>Ada dua jalur yang perlu dibedakan: <strong>saat server menyala</strong>
(model dibangun) dan <strong>saat user membuka halaman</strong> (rekomendasi
dihitung untuk user itu).</p>

<div class="flow">
<pre>
[1] data/processed/*.csv ──seed──▶ SQLite gamediscover.db
        (games, seed_ratings, seed_demographics, user_demographics, library)
                            │
[2] server start (lifespan) ▼
        load_recommender()  ──▶  HybridRecommender(...)
        bangun: pop, R (residual), item_sim, SVD, tabel segmen demografis
                            │
[3] user buka halaman (GET / atau GET /game/{id}) ▼
        get_user_data(user) ──▶ (ur, owned, demo)
        home:   rec.recommend_for(ur, demo, owned, k=12, mode="hybrid")
        detail: rec.similar_games(game_id, 6)
                            │
[4] render HTML ──▶ tulisan "Recommended for You" / "Game Serupa"
</pre>
</div>

<h3>2.1 Saat server menyala &mdash; model dibangun</h3>
<p><code>lifespan</code> di <code>app/main.py</code> memanggil
<code>load_recommender()</code>. Fungsi itu membaca 5 tabel lalu membangun objek
<code>HybridRecommender</code> yang berisi semua pra-perhitungan.</p>
""")

body.append(excerpt(MAIN, 26, 38, "app/main.py — lifespan (startup)"))
body.append(excerpt(REC, 352, 368, "app/recommender_hybrid.py — load_recommender()"))

body.append("""
<p>Perhatikan baris <code>lib["user_id"] = -lib["user_id"]</code>: id user web
yang memberi rating di <code>library</code> dinegasikan supaya tidak bentrok
dengan id user dataset (<code>seed_ratings</code>). Setelah itu, rating seed dan
rating web digabung menjadi satu matriks rating untuk collaborative filtering.</p>

<h3>2.2 Saat user membuka halaman &mdash; rekomendasi dihitung</h3>
<p>Di route <code>home</code> (<code>GET /</code>), data user diambil lewat
<code>get_user_data(conn, user_id)</code> yang mengembalikan tiga hal:</p>
<ul>
  <li><code>ur</code> &mdash; dict <code>{game_id: rating}</code> dari library user (hanya yang sudah dirating);</li>
  <li><code>owned</code> &mdash; himpunan semua game yang ada di library (sudah dimiliki);</li>
  <li><code>demo</code> &mdash; tuple <code>(age_group, gender, country)</code> dari tabel <code>user_demographics</code>, atau <code>None</code> bila belum diisi.</li>
</ul>
""")

body.append(excerpt(REC, 371, 381, "app/recommender_hybrid.py — get_user_data()"))
body.append(excerpt(MAIN, 202, 228, "app/main.py — route home: memanggil recommend_for"))

body.append("""
<p>Jika user belum punya data demografis <em>dan</em> belum punya game di
library, ia diarahkan ke <code>/onboarding</code> (baris 205–206).
Sebaliknya bila sudah mengisi, baris <code>rec.recommend_for(...)</code>
menghitung 12 game teratas yang dirender sebagai bagian
<strong>"Recommended for You"</strong> di <code>home.html</code>.</p>
""")

# --- Data & skema ---
body.append("""
<h2 id="data">3. Data yang Masuk ke Sistem</h2>
<p>Dataset hasil sampling Kaggle terdiri dari 1.994 game, 5.000 user, dan
52.293 rating. Untuk sistem rekomendasi ada tiga kelompok data:</p>
""")

body.append(table(
    ["Tabel", "Kolom kunci", "Dipakai untuk"],
    [
        ["<code>games</code>", "game_id, title, tags, positive_ratio", "Katalog, <code>quality</code> (pecah seri), filter tag/navbar."],
        ["<code>seed_ratings</code>", "user_id, game_id, rating", "Matriks rating dataset (kolaboratif) + popularitas."],
        ["<code>seed_demographics</code>", "user_id, age_group, gender, country, is_dummy", "Data demografis user dataset (dummy sintetis)."],
        ["<code>user_demographics</code>", "user_id, age_group, gender, country", "Data demografis user web (isian onboarding)."],
        ["<code>library</code>", "user_id, game_id, rating", "Game milik user web; ratingnya masuk ke <code>ur</code> dan ke matriks rating."],
    ]))

body.append("""
<h3>3.1 Data demografis dummy untuk user dataset</h3>
<p>Dataset asli tidak punya kolom umur/gender/negara. Karena itu
<code>scripts/generate_demographics.py</code> membuat data dummy yang
<strong>sengaja dikorelasikan dengan selera</strong>: user dikelompokkan dengan
KMeans (k=12, seed 42) berdasarkan pola rating-nya, lalu tiap cluster dipetakan
ke satu kombinasi <code>(age_group, gender, country)</code> yang unik. Hasilnya
tiap segmen punya preferensi yang khas sehingga metode demographic terlihat
bekerja. Kolom <code>is_dummy = 1</code> menandai bahwa ini data sintetis.</p>
""")

body.append("""
<h3>3.2 Matriks yang dibentuk</h3>
<p>Di dalam <code>HybridRecommender.__init__</code> empat struktur utama dibuat
sekali di awal (pra-perhitungan):</p>
<ol>
  <li><strong>Popularitas</strong> <code>self.pop</code> &mdash; <code>ln(1 + jumlah rating ≥ 4)</code> per game, diskala 0–1.</li>
  <li><strong>Matriks residual</strong> <code>self.R</code> &mdash; <code>rating − mean(user)</code>, disimpan sparse (CSR) ukuran <em>user × item</em>.</li>
  <li><strong>Item similarity</strong> <code>self.item_sim</code> &mdash; cosine co-occurrence biner antar-item + shrinkage.</li>
  <li><strong>Faktor SVD</strong> <code>self.user_factors</code>, <code>self.item_factors</code> &mdash; hasil <code>svds</code> pada <code>R</code> (16 faktor).</li>
</ol>
""")

body.append(excerpt(REC, 63, 135, "HybridRecommender.__init__: indeks, popularitas, residual, SVD, item similarity"))

body.append("""
<p>Penjelasan singkat baris kunci:</p>
<ul>
  <li><strong>baris 86–89</strong> &mdash; popularitas: hanya rating ≥ 4 yang dihitung, di-<code>log1p</code> lalu dibagi nilai maksimum sehingga rentangnya 0–1.</li>
  <li><strong>baris 91–102</strong> &mdash; mean tiap user dihitung, lalu residual <code>rating − user_mean</code> masuk ke <code>self.R</code> (CSR sparse).</li>
  <li><strong>baris 104–117</strong> &mdash; SVD: <code>svds(self.R, k=16)</code>; <code>u*s</code> menjadi faktor user, <code>vt.T</code> faktor item.</li>
  <li><strong>baris 119–132</strong> &mdash; item-based: <code>B</code> adalah matriks biner user×item; <code>B.T @ B</code> = jumlah user yang merating kedua game (<code>co</code>); cosine biner lalu dikali shrinkage <code>co / (co + 10)</code>.</li>
</ul>

<h3>3.3 Statistik per segmen demografis</h3>
<p><code>_build_demographics</code> menempelkan atribut demografis ke setiap
rating, lalu menghitung <strong>jumlah bobot positif <code>max(rating − 2, 0)</code></strong>
per segmen dan per game. Rating 1–2 tidak menyumbang; rating 3–5 menyumbang 1–3.</p>
""")

body.append(excerpt(REC, 140, 168, "_build_demographics: memetakan user → (age, gender, country) dan tabel segmen"))

# --- Tiga komponen ---
body.append("""
<h2 id="komponen">4. Tiga Komponen Skor</h2>
<p>Semua komponen menghasilkan <strong>vektor skor 0–1 sepanjang jumlah game</strong>
(1.994 angka). Yang berbeda hanya cara mengisinya.</p>

<h3>4.1 Demographic Filtering &mdash; <code>_demo_scores()</code></h3>
<p>Untuk user dengan atribut <code>(age, gender, country)</code>:</p>
<ol>
  <li>Ambil skor mentah segmen untuk tiap atribut (age, gender, country) dari tabel segmen, normalisasi tiap segmen 0–1 (<code>_seg_scores</code>).</li>
  <li>Gabung dengan bobot <strong>age 0.5, gender 0.25, country 0.25</strong>.</li>
  <li>Bila salah satu atribut tidak ada, bobot dinormalisasi atas atribut yang tersedia (fallback bertingkat).</li>
  <li>Normalisasi hasil gabungan ke 0–1.</li>
  <li>Bila user tidak punya demografis sama sekali → <code>return self.pop</code> (fallback popularitas).</li>
</ol>
""")

body.append(excerpt(REC, 170, 216, "_seg_scores() dan _demo_scores()"))

body.append("""
<h3>4.2 Item-based CF &mdash; <code>_ib_scores()</code></h3>
<p>Diberi <code>ur = {game_id: rating}</code> milik user:</p>
<ol>
  <li>Bobot tiap game yang dirating = <code>max(rating − 2, 0)</code>. Bila semua bobot nol, bobot disamakan 1.</li>
  <li>Skor tiap game target = jumlah <code>bobot_k × item_sim[target, k]</code> atas game <em>k</em> yang dirating user &mdash; yaitu seberapa mirip game target dengan game-game yang disukai user.</li>
  <li>Normalisasi 0–1.</li>
</ol>
<p>Kemiripan item-item sepenuhnya dari pola rating (bukan tags): dua game mirip
bila banyak user yang sama merating keduanya. Faktor shrinkage
<code>co/(co+10)</code> meredam pasangan game yang co-rating-nya sedikit.</p>
""")

body.append(excerpt(REC, 221, 250, "_ib_scores(): skor item-based dari co-occurrence cosine"))

body.append("""
<h3>4.3 Model-based CF (SVD) &mdash; <code>_svd_scores()</code></h3>
<p>Prediksi rating semua game untuk user = <code>user_mean + item_factors · user_factor</code>.
Ada tiga kemungkinan masukan:</p>
<ul>
  <li><code>uid</code> ada di indeks user model (user dataset) → pakai faktor user baris itu;</li>
  <li>tidak ada <code>uid</code> tapi ada <code>ur</code> (user web) → faktor user dihitung dari
    <code>(rating − mean) @ item_factors[item yang dirating]</code>;</li>
  <li>tidak ada keduanya → fallback popularitas.</li>
</ul>
<p>Hasilnya dinormalisasi 0–1.</p>
""")

body.append(excerpt(REC, 284, 309, "_svd_scores(): prediksi rating dari faktor laten SVD"))

# --- Hybrid ---
body.append("""
<h2 id="hybrid">5. Hybrid: Menggabungkan Ketiganya</h2>
<p>Fungsi <code>recommend_for</code> adalah pintu masuk semua mode
(<code>pop</code>, <code>demo</code>, <code>ib</code>, <code>svd</code>,
<code>hybrid</code>). Untuk mode <code>hybrid</code>:</p>
<pre class="formula">skor = w_demo × demo + w_ib × item_cf + w_svd × sdv + GAMMA × kualitas</pre>
<p>Bobot <code>(w_demo, w_ib, w_svd)</code> berubah sesuai <strong>banyaknya rating
user</strong> &mdash; inilah mekanisme mengatasi <em>cold start</em>:</p>
""")

body.append(table(
    ["Jumlah rating user (<code>len(ur)</code>)", "w_demo", "w_ib", "w_svd", "Pengertian"],
    [
        ["0 (cold start)", "1.00", "0.00", "0.00", "100% demographic — belum ada interaksi."],
        ["1–4", "0.60", "0.25", "0.15", "Demographic masih dominan, CF mulai masuk."],
        ["≥ 5", "0.15", "0.70", "0.15", "CF dominan, demographic jadi pendukung."],
    ]))

body.append(excerpt(REC, 42, 60, "Konstanta bobot & _hybrid_weights()"))
body.append(excerpt(REC, 314, 349, "recommend_for(): semua mode dan seleksi top-k"))

body.append("""
<p>Beberapa detail penting di <code>recommend_for</code>:</p>
<ul>
  <li><strong>baris 325</strong> — <code>owned = set(owned) | set(ur)</code>: game yang sudah dimiliki <em>atau</em> sudah dirating dikeluarkan.</li>
  <li><strong>baris 336</strong> — bobot hybrid dipilih lewat <code>_hybrid_weights(len(ur))</code>.</li>
  <li><strong>baris 341</strong> — pecah seri kecil: <code>GAMMA × quality</code> (persentase ulasan positif / 100).</li>
  <li><strong>baris 343–346</strong> — game owned diberi skor <code>-inf</code> supaya tidak mungkin muncul.</li>
  <li><strong>baris 348–349</strong> — urutkan skor menurun, ambil <code>k</code> teratas, kembalikan <code>game_id</code>-nya.</li>
</ul>
""")

# --- similar games ---
body.append("""
<h2 id="serupa">6. Game Serupa (Halaman Detail)</h2>
<p>Halaman <code>GET /game/{game_id}</code> memanggil
<code>rec.similar_games(game_id, 6)</code>. Fungsinya:</p>
<ol>
  <li>Ambil baris <code>item_sim[i]</code> untuk game yang dibuka &mdash; skor kemiripan ke semua game.</li>
  <li>Kosongkan game itu sendiri (<code>-inf</code>), urutkan menurun.</li>
  <li>Ambil 6 teratas yang skornya &gt; 0; bila kurang, lengkapi dengan popularitas.</li>
</ol>
""")

body.append(excerpt(REC, 252, 279, "similar_games(): kemiripan berbasis item-based CF"))
body.append(excerpt(MAIN, 233, 245, "app/main.py — route detail memanggil similar_games"))

# --- Screenshot ---
body.append("""
<h2 id="tampilan">7. Tampilan Browser &mdash; Patokan Setiap Bagian</h2>
<p>Bagian ini menghubungkan logika di atas dengan apa yang tampil di browser.
Screenshot diambil dengan akun demo <strong><code>demo_hybrid</code></strong>
(password <code>rahasia123</code>) yang dibuat lewat alur web asli: register,
onboarding demografis (18–24, Male, Indonesia), lalu memberi rating. Akun ini
dibiarkan tersimpan di database sebagai contoh.</p>
<p>Pada setiap screenshot, posisi "Recommended for You" dan "Game Serupa" adalah
tempat hasil <code>recommend_for</code> dan <code>similar_games</code> dirender
oleh template.</p>
""")

body.append("""
<h3>7.1 Register</h3>
<p>User membuat akun di <code>/register</code>. Setelah berhasil, user
diarahkan ke <code>/onboarding</code> (303).</p>
""")
body.append(img("01_register.png", "Halaman register (/register)"))

body.append("""
<h3>7.2 Onboarding demografis &mdash; sumber <code>demo</code></h3>
<p>Form <code>/onboarding</code> mengisi tiga atribut yang menjadi
<code>demo = (age_group, gender, country)</code>. Data disimpan ke tabel
<code>user_demographics</code> (<code>INSERT ... ON CONFLICT DO UPDATE</code>).
Nilai inilah yang membuat <strong>cold start</strong> tetap personal.</p>
""")
body.append(img("02_onboarding.png", "Halaman onboarding demografis (/onboarding) — pilih umur, gender, negara"))

body.append("""
<h3>7.3 Home saat <em>cold start</em> &mdash; sinyal 100% demographic</h3>
<p>Setelah onboarding, user belum punya rating (<code>len(ur) = 0</code>).
<code>_hybrid_weights(0)</code> mengembalikan <code>(1.0, 0.0, 0.0)</code>,
sehingga skor murni <code>_demo_scores(demo)</code> + tie-breaker kualitas.
Bagian <strong>"Recommended for You"</strong> di bawah ini adalah keluarannya.</p>
<div class="callout">
Untuk akun demo (18–24, Male, Indonesia) dengan kondisi awal ini, 6 teratasnya:
<strong>No Man's Sky, Borderlands 2, Arma 3, Among Us, Sea of Thieves 2023 Edition, Project Zomboid</strong>
(skor demo 1.00 → 0.58). Angka ini berasal dari tabel segmen umur+gender+negara tersebut.
</div>
""")
body.append(img("03_home_coldstart.png", "Home setelah onboarding (cold start) — \"Recommended for You\" = hasil demographic filtering"))

body.append("""
<h3>7.4 Halaman detail &mdash; "Game Serupa" dari item-based CF</h3>
<p>Game yang dibuka di sini adalah <strong>No Man's Sky</strong> (salah satu hasil
rekomendasi demographic). Bagian <strong>"Game Serupa"</strong> di bawah halaman
adalah hasil <code>similar_games(275850, 6)</code>: Elite Dangerous, Cyberpunk 2077,
Destiny 2, Fallout 76, Beat Saber, Fallout 4.</p>
""")
body.append(img("04_detail_game_serupa.png", "Detail game No Man's Sky — bagian \"Game Serupa\" (item-based CF)"))

body.append("""
<h3>7.5 My Library &mdash; rating mengubah <code>ur</code></h3>
<p>Game ditambahkan ke library lalu diberi rating bintang (1–5). Rating
tersimpan di tabel <code>library</code> dan pada request berikutnya menjadi
<code>ur</code> milik user, yang masuk ke perhitungan item-based CF &amp; SVD.</p>
""")
body.append(img("05_library_rating.png", "My Library — bintang rating yang memberi modal collaborative filtering"))

body.append("""
<h3>7.6 Home setelah banyak rating &mdash; hybrid dengan CF dominan</h3>
<p>Setelah 6 game dirating (<code>len(ur) = 6 ≥ 5</code>), bobot berubah menjadi
<code>(0.15, 0.70, 0.15)</code>: item-based CF dominan, demographic tetap
pendukung. "Recommended for You" sekarang berisi campuran sinyal CF.</p>
<div class="callout">
Contoh breakdown skor 2 game teratas untuk akun demo setelah rating:
<br>• <strong>Fallout 4</strong> → demo 0.44, ib 0.23, svd 0.10 → total 0.258
<br>• <strong>Rust</strong> → demo 0.32, ib 0.22, svd 0.16 → total 0.241
<br>Perhitungan: 0.15×demo + 0.70×ib + 0.15×svd + 0.02×kualitas.
</div>
""")
body.append(img("06_home_hybrid_after_ratings.png", "Home setelah 6 rating — \"Recommended for You\" = hybrid (CF dominan)"))

body.append("""
<h3>7.7 Halaman login</h3>
""")
body.append(img("07_login.png", "Halaman login (/login)"))

# --- Ringkasan angka ---
body.append("""
<h2 id="evaluasi">8. Evaluasi Singkat (Ringkasan)</h2>
<p>Evaluasi offline memakai protokol: 300 user uji (minimal 10 rating), 20%
rating tiap user disembunyikan, model dibangun tanpa rating itu, item relevan =
rating tersembunyi ≥ 4, K = 10. Kolom terakhir menunjukkan keunggulan hybrid.</p>
""")

body.append(table(
    ["Metode", "Precision@10", "Recall@10"],
    [
        ["Popularitas (baseline)", "0.0169", "0.0608"],
        ["Demographic", "0.0248", "0.0960"],
        ["Item-based CF", "0.0345", "0.1280"],
        ["Model-based SVD", "0.0107", "0.0474"],
        ["<strong>Hybrid</strong>", "<strong>0.0366</strong>", "<strong>0.1410</strong>"],
    ]))

body.append("""
<p><strong>Cara membaca:</strong> hybrid paling tinggi karena menggabungkan sinyal
yang saling melengkapi. Item-based CF penyumbang terkuat; demographic membantu
terutama untuk user dengan sedikit rating (cold start). Data demografis bersifat
dummy sintetis, jadi hasil ini menunjukkan <em>alurnya bekerja</em>, bukan klaim
akurasi data nyata.</p>

<h3>Urutan penjelasan yang disarankan saat presentasi</h3>
<ol>
  <li><strong>Data</strong>: 3 kelompok data (rating, demografis, katalog) dan matriks yang dibentuk saat startup (Bagian 3).</li>
  <li><strong>Tiga komponen</strong>: demographic, item-based CF, SVD — masing-masing menghasilkan skor 0–1 (Bagian 4).</li>
  <li><strong>Hybrid</strong>: bobot adaptif berdasarkan jumlah rating → cold start = 100% demographic (Bagian 5 + tabel).</li>
  <li><strong>Contoh nyata</strong>: home cold start (screenshot 7.3) vs setelah rating (7.6), "Game Serupa" (7.4).</li>
  <li><strong>Bukti</strong>: tabel evaluasi Precision/Recall@10 (Bagian 8).</li>
</ol>
""")

# --- CSS ---
CSS = """
:root { --ink:#1c2430; --mut:#5a6675; --line:#d9e0e8; --acc:#0d6efd; --bg:#f7f9fc; }
* { box-sizing: border-box; }
body { font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  color: var(--ink); line-height: 1.55; font-size: 10.5pt; margin: 0; }
.cover { text-align:center; padding: 90px 24px 70px; border-bottom: 2px solid var(--line);
  background: linear-gradient(180deg,#eef4ff 0%,#ffffff 100%); }
.kicker { text-transform:uppercase; letter-spacing:.12em; color:var(--acc); font-weight:700; font-size:9pt; }
.cover h1 { font-size: 30pt; margin: 8px 0 2px; }
.cover h2 { font-size: 15pt; font-weight: 600; margin: 0 0 8px; color: var(--ink); }
.cover .sub { color: var(--mut); }
.cover .meta { color: var(--mut); font-size: 9pt; }
h2 { font-size: 15pt; margin: 30px 0 6px; padding-top: 10px; border-top: 1px solid var(--line); }
h3 { font-size: 11.5pt; margin: 18px 0 4px; color: #123; }
p, li { font-size: 10.5pt; }
code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 9pt;
  background: #eef2f7; padding: 1px 4px; border-radius: 3px; }
figure.code { margin: 8px 0 14px; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
figure.code figcaption { background:#eef2f7; padding:4px 8px; font-size:8.5pt; color:var(--mut); }
figure.code pre { margin:0; padding:10px 12px; background:#0f172a; color:#e2e8f0; overflow-x:auto;
  font-size: 7.6pt; line-height: 1.45; }
figure.code code { background: transparent; padding: 0; color: inherit; }
figure.code .lines { text-align:right; font-size:7.5pt; color:var(--mut); padding:2px 8px; background:#f7f9fc; }
figure.shot { margin: 12px 0 18px; page-break-inside: avoid; }
figure.shot img { max-width: 100%; border: 1px solid var(--line); border-radius: 6px; }
figure.shot figcaption { font-size: 8.5pt; color: var(--mut); margin-top: 4px; }
table { width:100%; border-collapse: collapse; margin: 8px 0 14px; font-size: 9.5pt; }
th, td { border: 1px solid var(--line); padding: 5px 8px; text-align: left; vertical-align: top; }
th { background: #eef2f7; }
.callout { background:#f0f7ff; border-left: 4px solid var(--acc); padding: 8px 12px;
  margin: 10px 0; font-size: 9.8pt; border-radius: 0 6px 6px 0; }
pre.formula { background:#0f172a; color:#e2e8f0; padding:10px 14px; border-radius:6px;
  font-size: 10pt; text-align:center; }
.flow pre { border: 1px dashed var(--line); border-radius: 6px; padding: 10px 14px;
  background: #fbfcfe; font-size: 8pt; line-height: 1.5; }
@page { size: A4; margin: 14mm 13mm; }
h2 { page-break-after: avoid; }
h3 { page-break-after: avoid; }
@media print { figure.code pre { white-space: pre-wrap; word-break: break-word; } }
"""

html_doc = f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>Alur Logika Sistem Rekomendasi — Game Discover</title>
<style>{CSS}</style>
</head>
<body>
{''.join(body)}
</body>
</html>"""

out_html = DOCS / "alur-logika-rekomendasi.html"
out_html.write_text(html_doc, encoding="utf-8")
print("HTML:", out_html)
print("Jalankan: node docs/cetak_pdf.mjs  (untuk membuat PDF)")
