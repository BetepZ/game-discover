import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

BETA = 0.3     # bobot popularitas
GAMMA = 0.05   # bobot kualitas (persentase ulasan positif), pemecah seri


def _tok(s):
    return [t for t in s.split("|") if t]


class Recommender:
    def __init__(self, games, ratings):
        self.games = games.reset_index(drop=True)
        self.gids = self.games["game_id"].to_numpy()
        self.idx = {g: i for i, g in enumerate(self.gids)}
        self.quality = self.games["positive_ratio"].fillna(
            0).to_numpy() / 100.0

        # Content-based: TF-IDF pada tags
        self.vec = TfidfVectorizer(
            tokenizer=_tok, lowercase=False, token_pattern=None)
        self.X = self.vec.fit_transform(self.games["tags"].fillna(""))
        self.cb_sim = cosine_similarity(self.X).astype(np.float32)

        # Popularitas: jumlah rating >= 4 per game, skala log, dinormalisasi 0-1
        r = ratings[ratings["game_id"].isin(self.idx)].drop_duplicates([
            "user_id", "game_id"])
        i_idx = r["game_id"].map(self.idx).to_numpy()
        high = r["rating"].to_numpy() >= 4
        pop = np.bincount(i_idx[high], minlength=len(
            self.gids)).astype(np.float32)
        self.pop = np.log1p(pop) / max(float(np.log1p(pop).max()), 1e-9)

    def _cb_scores(self, ur, genres):
        """Skor content-based: cosine(profil user, vektor game)."""
        prof = None
        if ur:
            ids = [self.idx[g] for g in ur if g in self.idx]
            w = np.array([max(ur[self.gids[i]] - 2, 0)
                         for i in ids], dtype=np.float32)
            if w.sum() > 0:
                prof = normalize(csr_matrix(w) @ self.X[ids])
        if genres:
            gv = normalize(self.vec.transform([genres]))
            prof = gv if prof is None else normalize(prof + 0.5 * gv)
        if prof is None:
            return np.zeros(len(self.gids), dtype=np.float32)
        return cosine_similarity(prof, self.X).ravel()

    def recommend_for(self, ur, genres="", owned=None, k=12, mode="cb"):
        """ur: {game_id: rating}; genres: 'Action|RPG'; mode: cb | pop"""
        owned = set(owned or ()) | set(ur)
        if mode == "pop":
            score = self.pop.copy()
        else:
            score = self._cb_scores(ur, genres) + BETA * self.pop
        score = score + GAMMA * self.quality
        for g in owned:
            if g in self.idx:
                score[self.idx[g]] = -np.inf
        return [int(self.gids[i]) for i in np.argsort(-score)[:k]]

    def similar_games(self, game_id, k=6):
        i = self.idx[game_id]
        s = self.cb_sim[i].copy()
        s[i] = -1
        return [int(self.gids[j]) for j in np.argsort(-s)[:k]]


def load_recommender():
    from app.database import get_conn
    with get_conn() as conn:
        games = pd.read_sql(
            "SELECT game_id, title, tags, positive_ratio FROM games", conn)
        seed = pd.read_sql(
            "SELECT user_id, game_id, rating FROM seed_ratings", conn)
        lib = pd.read_sql(
            "SELECT user_id, game_id, rating FROM library WHERE rating IS NOT NULL", conn)
    lib["user_id"] = -lib["user_id"]   # hindari bentrok id dengan user dataset
    return Recommender(games, pd.concat([seed, lib], ignore_index=True))


def get_user_data(conn, user_id):
    rows = conn.execute(
        "SELECT game_id, rating FROM library WHERE user_id=?", (user_id,)).fetchall()
    ur = {r["game_id"]: r["rating"] for r in rows if r["rating"]}
    owned = {r["game_id"] for r in rows}
    row = conn.execute(
        "SELECT favorite_genres FROM users WHERE user_id=?", (user_id,)).fetchone()
    return ur, owned, (row["favorite_genres"] if row else "")
