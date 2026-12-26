// Cetak docs/alur-logika-rekomendasi.html menjadi PDF dengan Playwright Chromium.
// Jalankan dari root proyek: node docs/cetak_pdf.mjs
import { existsSync, readdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve, join } from 'node:path';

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

const htmlPath = resolve('docs/alur-logika-rekomendasi.html');
const pdfPath = resolve('docs/alur-logika-rekomendasi.pdf');

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
await page.goto(pathToFileURL(htmlPath).href, { waitUntil: 'networkidle' });
await page.pdf({
  path: pdfPath,
  format: 'A4',
  printBackground: true,
  margin: { top: '12mm', bottom: '12mm', left: '12mm', right: '12mm' },
});
await browser.close();
console.log('PDF dibuat:', pdfPath);
