"""Generate data demografis dummy untuk user dataset (seed_ratings).

Pendekatan: user dikelompokkan berdasarkan pola rating-nya (KMeans pada
matriks user x game yang di-mean-center), lalu tiap cluster dipetakan ke
kombinasi atribut demografis tertentu. Dengan demikian tiap segmen punya
preferensi yang khas, sehingga metode demographic benar-benar terlihat bekerja.

Output: data/processed/demographics.csv
        (user_id, age_group, gender, country, is_dummy=1)

Catatan: data ini SINTETIS, tidak berasal dari atribut pengguna nyata.
Seed tetap (42) agar hasil deterministik. Skrip ini hanya membaca DB,
tidak menghapus atau mengubah tabel apa pun.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize

from app.database import get_conn

SEED = 42
N_CLUSTERS = 12

AGE_GROUPS = ["13-17", "18-24", "25-34", "35-44", "45+"]
GENDERS = ["Male", "Female", "Other"]
COUNTRIES = ["Indonesia", "Malaysia", "Singapore", "US", "Japan", "Other"]

# Kombinasi unik (age_group, gender, country) untuk tiap cluster KMeans.
# 12 cluster -> 12 kombinasi unik.
SEGMENTS = [
    ("13-17", "Male", "US"),
    ("13-17", "Female", "Japan"),
    ("18-24", "Male", "Indonesia"),
    ("18-24", "Female", "US"),
    ("18-24", "Male", "Singapore"),
    ("25-34", "Male", "Indonesia"),
    ("25-34", "Female", "Malaysia"),
    ("25-34", "Male", "US"),
    ("35-44", "Female", "Japan"),
    ("35-44", "Male", "Malaysia"),
    ("45+", "Female", "Indonesia"),
    ("45+", "Other", "Other"),
]


def main():
    with get_conn() as conn:
        ratings = pd.read_sql(
            "SELECT user_id, game_id, rating FROM seed_ratings", conn)

    # Matriks user x game, dipusatkan per baris (mean-centering) agar
    # kemiripan pola rating yang menonjol, bukan skala absolut.
    utab = ratings.pivot_table(
        index="user_id", columns="game_id", values="rating", fill_value=0)
    X = utab.to_numpy(dtype=np.float32)
    Xc = normalize(X - X.mean(axis=1, keepdims=True))

    km = KMeans(n_clusters=N_CLUSTERS, random_state=SEED, n_init=10)
    labels = km.fit_predict(Xc)

    mapped = [SEGMENTS[c] for c in labels]
    out = pd.DataFrame({
        "user_id": utab.index.to_numpy(),
        "age_group": [m[0] for m in mapped],
        "gender": [m[1] for m in mapped],
        "country": [m[2] for m in mapped],
        "is_dummy": 1,
    })

    path = "data/processed/demographics.csv"
    out.to_csv(path, index=False)

    print(f"Tersimpan: {path} ({len(out)} user)")
    print("\nUkuran cluster:")
    print(pd.Series(labels).value_counts().sort_index().to_string())
    print("\nDistribusi age_group:")
    print(out["age_group"].value_counts().sort_index().to_string())
    print("\nDistribusi gender:")
    print(out["gender"].value_counts().to_string())
    print("\nDistribusi country:")
    print(out["country"].value_counts().to_string())


if __name__ == "__main__":
    main()
