"""Evaluasi offline: Precision@10 dan Recall@10 untuk 5 mode rekomendasi.

Protokol (sama dengan evaluasi content-based sebelumnya agar sebanding):
- Sumber: seed_ratings + seed_demographics.
- 300 user uji (minimal 10 rating), dipilih acak seed 42.
- Per user: 20% rating disembunyikan sebagai test (minimal 2), sisanya train.
- Rating relevan: rating test >= 4.
- Statistik demographic dihitung HANYA dari data train; kontribusi user yang
  sedang dievaluasi dikeluarkan dari agregat segmennya (leave-one-out) agar
  tidak bocor.
- Metrik: Precision@10 dan Recall@10.

Mode: pop, demo, ib (item-based), svd (model-based), hybrid.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from app.database import get_conn
from app import recommender_hybrid as rh

K, TEST_USERS, HOLDOUT = 10, 300, 0.2
SEED = 42


def to_dict(df):
    d = {}
    for u, g, r in df[["user_id", "game_id", "rating"]].itertuples(index=False):
        d.setdefault(u, {})[g] = r
    return d


def table(df, col):
    """dict[(nilai_segmen, game_id)] -> jumlah bobot positif (rating-2)+."""
    g = df.groupby([col, "game_id"])["rating"]
    w = np.maximum(g.sum() - 2.0 * g.count(), 0.0)
    return {k: float(v) for k, v in w.items()}


def main():
    rng = np.random.default_rng(SEED)

    with get_conn() as conn:
        games = pd.read_sql(
            "SELECT game_id, title, tags, positive_ratio FROM games", conn)
        ratings = pd.read_sql(
            "SELECT user_id, game_id, rating FROM seed_ratings", conn)
        demo = pd.read_sql(
            "SELECT user_id, age_group, gender, country FROM seed_demographics",
            conn)

    cnt = ratings["user_id"].value_counts()
    eligible = cnt[cnt >= 10].index.to_numpy()
    test_users = rng.choice(
        eligible, size=min(TEST_USERS, len(eligible)), replace=False)

    test_mask = pd.Series(False, index=ratings.index)
    for u, grp in ratings[ratings["user_id"].isin(test_users)].groupby("user_id"):
        n = max(2, int(len(grp) * HOLDOUT))
        test_mask.loc[rng.choice(grp.index.to_numpy(),
                                 size=n, replace=False)] = True
    train, test = ratings[~test_mask], ratings[test_mask]
    tr, te = to_dict(train), to_dict(test)

    demo_map = {
        int(r.user_id): (r.age_group, r.gender, r.country)
        for r in demo.itertuples(index=False)
    }
    train = train.copy()
    lookup = lambda x: demo_map.get(int(x), (None, None, None))
    train["age"] = train["user_id"].map(lambda x: lookup(x)[0])
    train["gender"] = train["user_id"].map(lambda x: lookup(x)[1])
    train["country"] = train["user_id"].map(lambda x: lookup(x)[2])

    # Model dibangun dari train saja (bukan seluruh seed_ratings).
    rec = rh.HybridRecommender(games, train, demo, None)

    # Agregat segmen dari seluruh train (untuk LOO: kurangi kontribusi user).
    full_tables = {
        "age": table(train.dropna(subset=["age"]), "age"),
        "gender": table(train.dropna(subset=["gender"]), "gender"),
        "country": table(train.dropna(subset=["country"]), "country"),
    }

    def loo_tables(u):
        """Agregat segmen tanpa kontribusi user u (leave-one-out)."""
        sub = train[train["user_id"] == u]
        out = {}
        for col, tbl in full_tables.items():
            t = dict(tbl)
            for row in sub.itertuples(index=False):
                key = (getattr(row, col), int(row.game_id))
                w = t.get(key, 0.0) - max(float(row.rating) - 2.0, 0.0)
                if w <= 0:
                    t.pop(key, None)
                else:
                    t[key] = w
            out[col] = t
        return out["age"], out["gender"], out["country"]

    modes = ["pop", "demo", "ib", "svd", "hybrid"]
    res = {m: [] for m in modes}

    for u in test_users:
        ur, held = tr[u], te[u]
        rel = {g for g, r in held.items() if r >= 4}
        if not rel:
            continue

        old = rec.seg_age, rec.seg_gender, rec.seg_country
        rec.seg_age, rec.seg_gender, rec.seg_country = loo_tables(u)
        demo_u = demo_map.get(int(u))

        for m in modes:
            ids = rec.recommend_for(ur, demo_u, k=K, mode=m)
            hit = len(rel & set(ids))
            res[m].append((hit / K, hit / len(rel)))

        rec.seg_age, rec.seg_gender, rec.seg_country = old

    print(f"Train: {len(train)} | Test: {len(test)} | Test users: {len(test_users)}")
    print(f"{'Metode':10s} {'Precision@10':>12s} {'Recall@10':>10s}")
    for m in modes:
        a = np.array(res[m])
        print(f"{m:10s} {a[:, 0].mean():12.4f} {a[:, 1].mean():10.4f}")


if __name__ == "__main__":
    main()
