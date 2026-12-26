"""Rekomendasi hybrid: Demographic Filtering + Collaborative Filtering.

Komponen:
1. Demographic filtering  -- skor preferensi per segmen (age_group, gender,
   country) dari bobot rating positif (rating-2)+, fallback bertingkat.
2. Item-based CF          -- cosine co-occurrence antar-item dari pola rating
   (bukan dari tags), dengan shrinkage keyakinan. Juga dipakai untuk fitur
   "Game Serupa".
3. Model-based CF (SVD)   -- faktorisasi matriks residual rating (user mean
   dikurangi) dengan svds untuk menangkap pola laten global.
4. Hybrid                 -- gabungan berbobot adaptif ketiga komponen di atas.

Kode content-based lama TIDAK dihapus; tetap ada di app/recommender.py.
Modul ini terpisah dari kode CB tersebut.

Mode untuk recommend_for(..., mode=...):
    "pop" | "demo" | "ib" | "svd" | "hybrid"

Konstanta bobot di bagian atas file agar mudah dieksperimen.

Bahasa: Indonesia untuk komentar, pesan, dan dokumentasi.
"""
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds

# ---------- konstanta demographic ----------
W_AGE, W_GENDER, W_COUNTRY = 0.5, 0.25, 0.25

# Pilihan atribut demografis (dipakai form onboarding dan validasi)
AGE_GROUPS = ["13-17", "18-24", "25-34", "35-44", "45+"]
GENDERS = ["Male", "Female", "Other"]
COUNTRIES = ["Indonesia", "Malaysia", "Singapore", "US", "Japan", "Other"]

# ---------- konstanta item-based CF ----------
IB_SHRINK = 10.0           # shrinkage keyakinan cosine (co-occurrence)

# ---------- konstanta SVD ----------
SVD_FACTORS = 16           # jumlah latent factor

# ---------- bobot hybrid adaptif (per jumlah rating user) ----------
# Kandidat ini dipilih lewat split validasi terpisah di scripts/evaluate.py
# (bukan pada test) agar tidak overfit ke data uji.
W_COLD = (1.0, 0.0, 0.0)      # 0 rating: 100% demographic (cold start)
W_FEW = (0.6, 0.25, 0.15)     # 1-4 rating: demographic masih dominan
W_RICH = (0.15, 0.70, 0.15)   # >= 5 rating: CF dominan, demographic pendukung

# Tie-breaker kecil: popularitas & kualitas
BETA = 0.05
GAMMA = 0.02


def _hybrid_weights(n_ratings):
    """Bobot (demo, ib, svd) berdasarkan jumlah rating user."""
    if n_ratings <= 0:
        return W_COLD
    if n_ratings < 5:
        return W_FEW
    return W_RICH


class HybridRecommender:
    def __init__(self, games, ratings, seed_demographics, user_demographics=None):
        self.games = games.reset_index(drop=True)
        self.gids = self.games["game_id"].to_numpy()
        self.idx = {int(g): i for i, g in enumerate(self.gids)}
        self.n_items = len(self.gids)

        self.quality = self.games["positive_ratio"].fillna(
            0).to_numpy(dtype=np.float32) / 100.0

        # Data rating: buang duplikat (user, game), hanya game yang ada di katalog.
        r = ratings.drop_duplicates(["user_id", "game_id"]).copy()
        r = r[r["game_id"].isin(self.idx)]
        if len(r) == 0:
            r = pd.DataFrame({"user_id": [], "game_id": [], "rating": []})

        self.uidx = {int(u): i for i, u in enumerate(r["user_id"].unique())}
        self.n_users = max(len(self.uidx), 1)

        ui = r["user_id"].map(self.uidx).to_numpy(dtype=np.int64)
        ii = r["game_id"].map(self.idx).to_numpy(dtype=np.int64)
        rv = r["rating"].to_numpy(dtype=np.float32)

        # ---------- popularitas: ln(1 + jumlah rating >= 4), skala 0-1 ----------
        high = rv >= 4
        pop = np.bincount(ii[high], minlength=self.n_items).astype(np.float32)
        self.pop = np.log1p(pop) / max(float(np.log1p(pop).max()), 1e-9)

        # ---------- mean per user & matriks residual ----------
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

        # ---------- SVD pada matriks residual ----------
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

        # ---------- item-based CF: cosine co-occurrence (biner) ----------
        # Pola "item mana dirating bersama oleh user yang sama" -- murni dari
        # rating, bukan dari tags. B = matriks biner user x item.
        B = csr_matrix((np.ones(len(rv), dtype=np.float32), (ui, ii)),
                       shape=(self.n_users, self.n_items), dtype=np.float32)
        # co[i, j] = jumlah user yang merating item i dan item j
        self.co = np.asarray((B.T @ B).toarray(), dtype=np.float32)
        pop_item = np.diag(self.co).copy()          # jumlah rating per item
        norms = np.sqrt(np.maximum(pop_item, 1e-9))
        # cosine biner: co_ij / (|i|^0.5 |j|^0.5), lalu shrinkage keyakinan
        S = self.co / (np.outer(norms, norms) + 1e-9)
        S = S * (self.co / (self.co + IB_SHRINK))
        self.item_sim = S.astype(np.float32)
        self.item_norms = pop_item                   # dipakai utk cek item kosong

        # ---------- demographic ----------
        self._build_demographics(r, seed_demographics, user_demographics)

    # ------------------------------------------------------------------
    # Demographic
    # ------------------------------------------------------------------
    def _build_demographics(self, ratings, seed_demo, user_demo):
        """Pra-hitung statistik rating per segmen (age, gender, country)."""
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

        def seg_table(cols):
            """dict[(key, game_id)] -> skor bobot positif (rating-2)+ segmen."""
            g = r.dropna(subset=cols).groupby(cols + ["game_id"])["rating"]
            w = np.maximum(g.sum() - 2.0 * g.count(), 0.0)
            return {k: float(v) for k, v in w.items()}

        self.seg_age = seg_table(["age"])
        self.seg_gender = seg_table(["gender"])
        self.seg_country = seg_table(["country"])

    def _seg_scores(self, table, key):
        """Skor mentah satu segmen (jumlah bobot positif per game)."""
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

    def _demo_scores(self, demo):
        """Skor demographic untuk user dengan atribut (age, gender, country)."""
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

        # Gabungkan dengan bobot; bobot dinormalisasi atas komponen yang tersedia
        # agar fallback bertingkat tetap adil (mis. hanya age yang tersedia).
        total_w = sum(w for _, w in parts)
        combined = np.zeros(self.n_items, dtype=np.float32)
        for sc, w in parts:
            combined += (w / total_w) * sc

        mx = float(combined.max())
        if mx > 0:
            combined = combined / mx
        return combined.astype(np.float32)

    # ------------------------------------------------------------------
    # Item-based CF
    # ------------------------------------------------------------------
    def _ib_scores(self, ur):
        """Prediksi skor item-based untuk user {game_id: rating}.

        Skor target = jumlah (dibobot) cosine co-occurrence antara item target
        dan item yang dirating user. Bobot dari keyakinan rating positif
        max(rating - 2, 0) agar rating rendah tidak ikut mendorong.
        """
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

        # sim[target] = sum_k w_k * item_sim[target, k]
        sim = self.item_sim[item_ids].T @ w        # n_items
        s = np.asarray(sim, dtype=np.float32)
        mx = float(s.max())
        if mx > 0:
            s = s / mx
        return s

    def similar_games(self, game_id, k=6):
        """Top-k game paling mirip berdasarkan item-based CF (co-occurrence)."""
        if game_id not in self.idx:
            return []
        i = self.idx[int(game_id)]
        if self.item_norms[i] <= 0:
            # item belum punya rating -> fallback popularitas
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

    # ------------------------------------------------------------------
    # Prediksi SVD
    # ------------------------------------------------------------------
    def _svd_scores(self, ur, uid=None):
        """Prediksi rating SVD untuk semua item, dinormalisasi 0-1."""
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

    # ------------------------------------------------------------------
    # Gabungan & rekomendasi
    # ------------------------------------------------------------------
    def recommend_for(self, ur, demo=None, owned=None, uid=None,
                      k=12, mode="hybrid"):
        """Rekomendasi untuk user.

        ur    : {game_id: rating} milik user
        demo  : (age_group, gender, country) atau None
        owned : set game_id yang sudah dimiliki (dikeluarkan dari hasil)
        uid   : user_id (opsional, agar profil SVD bisa langsung dipakai)
        mode  : "pop" | "demo" | "ib" | "svd" | "hybrid"
        """
        ur = ur or {}
        owned = set(owned or ()) | set(ur)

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

        for g in owned:
            i = self.idx.get(int(g))
            if i is not None:
                score[i] = -np.inf

        order = np.argsort(-score)
        return [int(self.gids[i]) for i in order[:k]]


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


def get_user_data(conn, user_id):
    """Ambil data user web: rating, owned, dan demografis (age, gender, country)."""
    rows = conn.execute(
        "SELECT game_id, rating FROM library WHERE user_id=?", (user_id,)).fetchall()
    ur = {r["game_id"]: r["rating"] for r in rows if r["rating"]}
    owned = {r["game_id"] for r in rows}
    drow = conn.execute(
        "SELECT age_group, gender, country FROM user_demographics WHERE user_id=?",
        (user_id,)).fetchone()
    demo = (drow["age_group"], drow["gender"], drow["country"]) if drow else None
    return ur, owned, demo
