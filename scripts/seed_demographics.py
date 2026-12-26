"""Isi tabel seed_demographics dari data/processed/demographics.csv.

ADITIF: hanya membuat tabel bila belum ada (CREATE TABLE IF NOT EXISTS) dan
mengganti isi tabel seed_demographics saja. Tabel lama (games, users, library,
seed_ratings) tidak disentuh sama sekali -- tanpa DELETE/DROP pada tabel lama.

Jika tabel seed_demographics sudah berisi data yang sama persis dengan CSV,
skrip berhenti tanpa mengubah apa pun. Untuk menimpa dengan CSV baru, pakai
flag --replace (hanya menghapus baris di tabel seed_demographics).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd

from app.database import get_conn, init_db


def main():
    replace = "--replace" in sys.argv

    init_db()  # idempoten: CREATE TABLE IF NOT EXISTS

    csv_path = "data/processed/demographics.csv"
    if not os.path.exists(csv_path):
        raise SystemExit(
            f"{csv_path} belum ada. Jalankan scripts/generate_demographics.py dulu.")

    demo = pd.read_csv(csv_path)
    expected = ["user_id", "age_group", "gender", "country", "is_dummy"]
    missing = [c for c in expected if c not in demo.columns]
    if missing:
        raise SystemExit(f"Kolom hilang di CSV: {missing}")

    with get_conn() as conn:
        existing = pd.read_sql(
            "SELECT user_id, age_group, gender, country, is_dummy "
            "FROM seed_demographics ORDER BY user_id", conn)

        same = (
            len(existing) == len(demo)
            and existing.reset_index(drop=True).equals(
                demo.sort_values("user_id").reset_index(drop=True))
        )
        if same and not replace:
            print("seed_demographics sudah sinkron dengan CSV; tidak ada perubahan.")
            print("seed_demographics:", len(existing))
            return

        if replace:
            conn.execute("DELETE FROM seed_demographics")
        else:
            # Tanpa --replace: hanya isi baris yang belum ada, jangan hapus.
            pass

        if replace:
            demo.to_sql("seed_demographics", conn,
                        if_exists="append", index=False)
        else:
            # Insert baris yang user_id-nya belum ada di tabel.
            have = set(existing["user_id"])
            new = demo[~demo["user_id"].isin(have)]
            if len(new):
                new.to_sql("seed_demographics", conn,
                           if_exists="append", index=False)
            else:
                print("Semua user_id sudah ada di seed_demographics; tidak ada perubahan.")

        conn.commit()
        n = conn.execute("SELECT COUNT(*) FROM seed_demographics").fetchone()[0]
        print("seed_demographics:", n)


if __name__ == "__main__":
    main()
