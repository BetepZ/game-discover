// Skrip screenshot untuk dokumentasi alur sistem rekomendasi.
// Dijalankan dari root proyek: node docs/screenshot.mjs
// Membuat/reset akun demo "demo_hybrid" lewat alur web asli (register ->
// onboarding demografis -> rating di library -> home), lalu mengambil
// screenshot tiap halaman ke docs/img/.
import { mkdirSync, existsSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

// Resolusi modul playwright tanpa path absolut mesin:
// 1) env PLAYWRIGHT_MODULE, 2) node_modules lokal, 3) cache npx (~/.npm/_npx).
function resolvePlaywright() {
  if (process.env.PLAYWRIGHT_MODULE) return process.env.PLAYWRIGHT_MODULE;
  if (existsSync('node_modules/playwright/index.mjs')) return join(process.cwd(), 'node_modules/playwright/index.mjs');
  const cache = join(process.env.HOME || '', '.npm', '_npx');
  if (existsSync(cache)) {
    for (const d of readdirSync(cache)) {
      const p = join(cache, d, 'node_modules', 'playwright', 'index.mjs');
      if (existsSync(p)) return p;
    }
  }
  throw new Error('playwright tidak ditemukan. Jalankan: npm i -D playwright');
}

const { chromium } = await import(resolvePlaywright());

const BASE = 'http://127.0.0.1:8765';
const OUT = 'docs/img';
mkdirSync(OUT, { recursive: true });

const USERNAME = 'demo_hybrid';
const PASSWORD = 'rahasia123';

// Hapus akun demo lama (bila ada) supaya alur dimulai dari nol.
execFileSync('python', ["-c", `
import sqlite3
c = sqlite3.connect('gamediscover.db')
uid = c.execute("SELECT user_id FROM users WHERE username=?", ("${USERNAME}",)).fetchone()
if uid:
    c.execute("DELETE FROM library WHERE user_id=?", (uid[0],))
    c.execute("DELETE FROM user_demographics WHERE user_id=?", (uid[0],))
    c.execute("DELETE FROM users WHERE user_id=?", (uid[0],))
    c.commit()
    print('akun demo lama dihapus')
`], { stdio: 'inherit' });

const browser = await chromium.launch({ headless: true });
const ctx = await browser.newContext({
  viewport: { width: 1280, height: 900 },
  deviceScaleFactor: 1,
});
const page = await ctx.newPage();

async function shot(name) {
  await page.waitForTimeout(1300); // beri waktu gambar CDN/lazy-load termuat
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
  console.log('screenshot:', name);
}

// 1. Register
await page.goto(`${BASE}/register`);
await page.fill('input[name="username"]', USERNAME);
await page.fill('input[name="password"]', PASSWORD);
await shot('01_register');
await Promise.all([page.waitForURL('**/onboarding'), page.click('form[action="/register"] button')]);

// 2. Onboarding demografis
await page.selectOption('select[name="age_group"]', '18-24');
await page.selectOption('select[name="gender"]', 'Male');
await page.selectOption('select[name="country"]', 'Indonesia');
await shot('02_onboarding');
await Promise.all([page.waitForURL(`${BASE}/`), page.click('form[action="/onboarding"] button')]);

// 3. Home setelah onboarding (cold-start: 100% demographic)
await page.waitForSelector('text=Recommended for You');
await shot('03_home_coldstart');

// 4. Buka salah satu game rekomendasi -> detail + Game Serupa
const firstRecHref = await page.locator('h4:has-text("Recommended for You") + .row .game-card a').first().getAttribute('href');
await page.goto(`${BASE}${firstRecHref}`);
await page.waitForSelector('text=Game Serupa');
await shot('04_detail_game_serupa');
const detailUrl = page.url();

// 5. Tambah ke library lalu beri rating lewat UI
await page.click('[data-add]');
await page.waitForSelector('[data-remove]');
await page.goto(`${BASE}/library`);
await page.waitForSelector('.stars');
// beri rating 5 bintang pada game pertama
await page.locator('.stars [data-rate="5"]').first().click();
await page.waitForSelector('text=Rating: 5/5');
await shot('05_library_rating');

// 6. Beri rating beberapa game lain agar bagian CF mulai aktif (>= 5 rating)
//    Ambil daftar game dari halaman catalog, buka via URL dan add+rate.
await page.goto(`${BASE}/`);
const cardLinks = await page.locator('.game-card a[href^="/game/"]').evaluateAll(
  els => [...new Set(els.map(e => e.getAttribute('href')))].slice(0, 20));
let rated = 1;
for (const href of cardLinks) {
  if (rated >= 6) break;
  await page.goto(`${BASE}${href}`);
  if (await page.locator('[data-add]').count() === 0) continue; // sudah di library
  await page.click('[data-add]');
  await page.waitForSelector('[data-remove]');
  await page.goto(`${BASE}/library`);
  await page.locator('.stars [data-rate="4"]').first().click();
  await page.waitForTimeout(300);
  rated++;
}

// 7. Home setelah banyak rating (hybrid dengan CF dominan)
await page.goto(`${BASE}/`);
await page.waitForSelector('text=Recommended for You');
await shot('06_home_hybrid_after_ratings');

// 8. Login page (tampilan)
await page.goto(`${BASE}/logout`);
await page.goto(`${BASE}/login`);
await shot('07_login');

console.log('detail_url:', detailUrl);
await browser.close();
console.log('SELESAI screenshot');
