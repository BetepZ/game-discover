"""Verifikasi otomatis untuk rekomender hybrid (tanpa menghapus data apa pun).

Mengecek:
- Mode pop/demo/ib/svd/hybrid berjalan tanpa error dan mengembalikan k hasil.
- Rekomendasi tidak memuat game yang sudah dimiliki/dirating.
- Cold-start (tanpa rating) tetap mendapat rekomendasi; user tanpa demografis
  fallback ke popularitas.
- similar_games mengembalikan k game, tanpa game itu sendiri.
- Kode content-based lama (app/recommender.py + backup_cb/) masih ada.
- Tabel lama di DB (games, users, library, seed_ratings) tidak berubah jumlah
  barisnya selama skrip ini berjalan (skrip ini read-only).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import get_conn
from app.recommender_hybrid import load_recommender

MODES = ["pop", "demo", "ib", "svd", "hybrid"]
DEMO = ("18-24", "Male", "Indonesia")
TABLES = ["games", "users", "library", "seed_ratings", "seed_demographics"]


def counts(conn):
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in TABLES}


def main():
    with get_conn() as conn:
        before = counts(conn)

    # 1. file CB lama masih ada
    assert os.path.exists("app/recommender.py"), "app/recommender.py hilang!"
    for f in ["README.md", "app/main.py", "app/recommender.py",
              "scripts/evaluate.py", "scripts/smoke_ui.py"]:
        assert os.path.exists(os.path.join("backup_cb", f)), f"backup_cb/{f} hilang!"
    print("1. kode content-based lama & backup_cb utuh OK")

    rec = load_recommender()
    n = len(rec.gids)

    # 2. semua mode jalan & mengembalikan k item
    for m in MODES:
        ids = rec.recommend_for({}, DEMO, k=10, mode=m)
        assert len(ids) == 10, f"{m}: hasil {len(ids)} != 10"
        assert len(set(ids)) == 10, f"{m}: ada duplikat"
    print("2. semua mode (pop/demo/ib/svd/hybrid) mengembalikan 10 item unik OK")

    # 3. item owned/rated tidak muncul lagi
    sample = rec.recommend_for({}, DEMO, k=5, mode="hybrid")
    ur = {sample[0]: 5, sample[1]: 4}
    owned = set(ur) | {sample[2]}
    ids = rec.recommend_for(ur, DEMO, owned=owned, k=12, mode="hybrid")
    assert not (set(ids) & owned), "game owned/rated masih muncul!"
    print("3. game owned/dirating dikeluarkan dari rekomendasi OK")

    # 4. cold-start: tanpa rating tetap dapat rekomendasi
    cold = rec.recommend_for({}, DEMO, k=10, mode="hybrid")
    assert len(cold) == 10
    assert len(rec.recommend_for({}, DEMO, k=10, mode="demo")) == 10
    print("4. cold-start (0 rating) tetap dapat rekomendasi OK")

    # 5. user tanpa demografis -> fallback popularitas
    fallback = rec.recommend_for({}, None, k=10, mode="hybrid")
    pop_top = rec.recommend_for({}, None, k=10, mode="pop")
    assert fallback == pop_top, "tanpa demografis harus fallback ke popularitas"
    print("5. tanpa demografis fallback ke popularitas OK")

    # 6. similar_games: k item, tanpa item itu sendiri
    gid = int(rec.gids[0])
    sim = rec.similar_games(gid, k=6)
    assert len(sim) == 6 and gid not in sim, "similar_games tidak valid"
    print("6. similar_games mengembalikan 6 game lain OK")

    # 7. DB tidak berubah (skrip read-only)
    with get_conn() as conn:
        after = counts(conn)
    assert before == after, f"jumlah baris DB berubah: {before} -> {after}"
    print(f"7. jumlah baris tabel DB tidak berubah: {after} OK")

    print("\nVERIFIKASI HYBRID LULUS")


if __name__ == "__main__":
    main()
