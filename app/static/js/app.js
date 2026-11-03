async function post(url, data) {
  const opt = { method: "POST" };
  if (data) opt.body = new URLSearchParams(data);
  const res = await fetch(url, opt);
  if (res.status === 401) { window.location.href = "/login"; return null; }
  return res.json();
}

document.addEventListener("click", async (e) => {
  // Add to Library
  const add = e.target.closest("[data-add]");
  if (add) {
    add.disabled = true;
    const r = await post("/library/add/" + add.dataset.add);
    if (r && r.ok) {
      add.outerHTML = '<a href="/library" class="btn btn-success btn-lg">✓ In Library</a> <button class="btn btn-outline-danger btn-lg" data-remove="' + add.dataset.add + '">Hapus dari Library</button>';
    } else {
      add.disabled = false;
      alert((r && r.error) || "Gagal menambahkan game.");
    }
    return;
  }

  // Rating bintang
  const star = e.target.closest("[data-rate]");
  if (star) {
    const box = star.closest(".stars");
    const n = parseInt(star.dataset.rate, 10);
    const r = await post("/library/rate/" + box.dataset.game, { rating: n });
    if (r && r.ok) {
      box.querySelectorAll(".star").forEach((s) =>
        s.classList.toggle("active", parseInt(s.dataset.rate, 10) <= n));
      const txt = box.parentElement.querySelector(".rating-text");
      if (txt) txt.textContent = "Rating: " + n + "/5";
    } else {
      alert((r && r.error) || "Gagal menyimpan rating.");
    }
  }
});

// Onboarding: maksimal 5 genre
const genreBoxes = document.querySelectorAll('input[name="genres"]');
if (genreBoxes.length) {
  const counter = document.getElementById("genre-count");
  const countChecked = () => document.querySelectorAll('input[name="genres"]:checked').length;
  genreBoxes.forEach((cb) => cb.addEventListener("change", () => {
    if (countChecked() > 5) { cb.checked = false; alert("Maksimal 5 genre."); }
    if (counter) counter.textContent = countChecked();
  }));
  if (counter) counter.textContent = countChecked();
}

// Hapus dari Library
document.addEventListener("click", async (e) => {
  const rm = e.target.closest("[data-remove]");
  if (!rm) return;
  if (!confirm("Hapus game ini dari library? Rating-nya ikut terhapus.")) return;
  rm.disabled = true;
  const r = await post("/library/remove/" + rm.dataset.remove);
  if (r && r.ok) {
    const item = rm.closest("[data-item]");
    if (item) {
      item.remove();
      const left = document.querySelectorAll("[data-item]").length;
      const cnt = document.getElementById("lib-count");
      if (cnt) cnt.textContent = "(" + left + " game)";
      if (left === 0) window.location.reload();
    } else {
      window.location.reload();
    }
  } else {
    rm.disabled = false;
    alert((r && r.error) || "Gagal menghapus game.");
  }
});
