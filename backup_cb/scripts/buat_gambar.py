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

# Gambar: perbandingan evaluasi (isi sesuai keluaran evaluate.py Anda)
precision = [0.0159, 0.0138]
recall = [0.0562, 0.0537]
x = np.arange(2)
w = 0.35
fig, ax = plt.subplots(figsize=(6.5, 4))
b1 = ax.bar(x - w / 2, precision, w, label="Precision@10")
b2 = ax.bar(x + w / 2, recall, w, label="Recall@10")
ax.bar_label(b1, fmt="%.4f", padding=2, fontsize=8)
ax.bar_label(b2, fmt="%.4f", padding=2, fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels(["Popularitas", "Content-based"])
ax.set_ylabel("Nilai")
ax.set_title("Perbandingan baseline popularitas dan content-based")
ax.legend()
plt.tight_layout()
plt.savefig("gambar_evaluasi.png", dpi=200)
print("Selesai: gambar_distribusi_rating.png dan gambar_evaluasi.png")
