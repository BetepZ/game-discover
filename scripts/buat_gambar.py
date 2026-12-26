import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Gambar: distribusi rating (dari data hasil olahan)
r = pd.read_csv("data/processed/ratings.csv")
dist = r["rating"].value_counts().sort_index()
fig, ax = plt.subplots(figsize=(6.5, 3.8))
bars = ax.bar(dist.index.astype(str), dist.values)
ax.bar_label(bars, fmt="%d", padding=2, fontsize=8)
ax.set_xlabel("Rating")
ax.set_ylabel("Jumlah rating")
ax.set_title("Distribusi rating pada data hasil sampling")
plt.tight_layout()
plt.savefig("gambar_distribusi_rating.png", dpi=200)
plt.close()

# Gambar: perbandingan evaluasi 5 mode (isi sesuai keluaran evaluate.py Anda)
# Diambil dari hasil scripts/evaluate.py terakhir.
labels = ["Popularitas", "Demographic", "Item-based CF", "SVD", "Hybrid"]
precision = [0.0169, 0.0248, 0.0345, 0.0107, 0.0366]
recall = [0.0608, 0.0960, 0.1280, 0.0474, 0.1410]
x = np.arange(len(labels))
w = 0.35
fig, ax = plt.subplots(figsize=(8.5, 4))
b1 = ax.bar(x - w / 2, precision, w, label="Precision@10")
b2 = ax.bar(x + w / 2, recall, w, label="Recall@10")
ax.bar_label(b1, fmt="%.4f", padding=2, fontsize=8)
ax.bar_label(b2, fmt="%.4f", padding=2, fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylabel("Nilai")
ax.set_title("Perbandingan 5 metode rekomendasi (Precision@10 dan Recall@10)")
ax.legend()
plt.tight_layout()
plt.savefig("gambar_evaluasi.png", dpi=200)
print("Selesai: gambar_distribusi_rating.png dan gambar_evaluasi.png")
