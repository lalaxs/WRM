'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createServer } = require('./preview');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const OUT = path.resolve('output/character-fox-ears-2026-11-06/qa');

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const server = createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  let browser;
  const checks = [];
  try {
    browser = await chromium.launch({ headless: true,
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
    for (const before of [true, false]) {
      const page = await browser.newPage({ viewport: { width: 1120, height: 1000 }, deviceScaleFactor: 1 });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      if (before) {
        await page.route('**/game-appearance.js*', route => {
          const body = fs.readFileSync(path.resolve('game-appearance.js'), 'utf8')
            .replace("id === 'fox' ? [{ key: 'fox', stage: 'face' }]", "id === 'fox' ? [{ key: 'fox', stage: 'head' }]");
          return route.fulfill({ contentType: 'application/javascript', body });
        });
        await page.route('**/NIE/lineages/*/fox.png', route => {
          const gender = new URL(route.request().url()).pathname.includes('/g/') ? 'g' : 'b';
          return route.fulfill({ contentType: 'image/png',
            body: fs.readFileSync(path.join(OUT, 'before-' + gender + '-fox.png')) });
        });
      }
      await page.goto('http://127.0.0.1:' + server.address().port + '/');
      await page.waitForFunction(() => window.GameAPI && !GameAPI.queries.persistence().locked);
      await page.evaluate(() => {
        document.body.replaceChildren();
        document.body.style.cssText = 'margin:0;background:#eee8f5';
        window.__foxQa = [];
        for (const gender of ['g', 'b']) {
          const grid = document.createElement('div'); grid.id = 'fox-' + gender;
          grid.style.cssText = 'display:grid;grid-template-columns:repeat(5,200px);gap:8px;padding:12px;width:max-content';
          const catalog = NIE_MANIFEST[gender];
          const looks = catalog.hairSets.concat(Array.from({ length: gender === 'g' ? 6 : 5 }, (_, i) => ({
            label: '原发型 ' + (i + 1), hou: Math.min(i, gender === 'g' ? 5 : 3), qian: i, cloth: 0
          })));
          for (const style of looks) {
            const card = document.createElement('div');
            card.style.cssText = 'padding:8px;text-align:center;background:white;border-radius:10px;color:#4a4063;font:14px sans-serif';
            const canvas = document.createElement('canvas'); canvas.style.cssText = 'width:180px;height:180px';
            const label = document.createElement('div'); label.textContent = (gender === 'g' ? '女 · ' : '男 · ') + style.label;
            const appearance = { gender, speciesId: 'fox', demonic: false,
              parts: { hair_hou: style.hou, hair_qian: style.qian, cloth: style.cloth,
                body: 0, eyes: 0, nose: 0, mouth: 0, deco: gender === 'g' ? 2 : 0 } };
            card.append(canvas, label); grid.appendChild(card);
            __foxQa.push({ canvas, appearance });
          }
          document.body.appendChild(grid);
        }
      });
      await page.waitForFunction(() => __foxQa.map(item => GameAPI.render.drawCharacterAppearance(
        item.canvas, item.appearance, { cssWidth: 180, cssHeight: 180 })).every(result => result === true));
      for (const gender of ['g', 'b']) await page.locator('#fox-' + gender).screenshot({
        path: path.join(OUT, (before ? 'before' : 'after') + '-' + gender + '-hairstyles.png') });
      const renders = await page.evaluate(() => __foxQa.map(item => ({ gender: item.appearance.gender,
        hair: item.appearance.parts.hair_qian, size: [item.canvas.width, item.canvas.height], png: item.canvas.toDataURL() })));
      assert(renders.every(item => item.size[0] === 180 && item.size[1] === 180));
      assert.deepStrictEqual(errors, []);
      checks.push({ version: before ? 'before' : 'after', errors, portraits: renders.map(item => ({
        gender: item.gender, hair: item.hair, size: item.size,
        sha256: crypto.createHash('sha256').update(Buffer.from(item.png.split(',')[1], 'base64')).digest('hex') })) });
      await page.close();
    }
    fs.writeFileSync(path.join(OUT, 'hairstyle-verification.json'), JSON.stringify({ checks }, null, 2) + '\n');
    console.log('Fox-ear visual QA: 31 female/male new and legacy hairstyles, before/after at fixed avatar scale.');
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
