// Cetak docs/alur-logika-rekomendasi.html menjadi PDF dengan Playwright Chromium.
// Jalankan dari root proyek: node docs/cetak_pdf.mjs
import { chromium } from '/Users/macbookpro/.npm/_npx/705bc6b22212b352/node_modules/playwright/index.mjs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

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
