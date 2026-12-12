'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createServer } = require('./preview');
const { packageH5 } = require('./package-h5');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const ART = require('../NIE/character-sets.json');
const EVIDENCE = path.resolve(process.env.ART_QA_OUTPUT || 'output/character-art-integration-2026-11-01');

async function main() {
  fs.mkdirSync(EVIDENCE, { recursive: true });
  const release = packageH5();
  const server = createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  let browser;
  const results = [];
  let referenceHashes;
  try {
    browser = await chromium.launch({ headless: true,
      channel: process.env.BROWSER_CHANNEL || undefined,
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined });
    for (const [label, prefix] of [['source', '/'], ['package', '/dist/h5/xiuxian-idle-h5/']]) {
      const context = await browser.newContext({ viewport: { width: 1440, height: 1120 }, deviceScaleFactor: 1 });
      const page = await context.newPage();
      const errors = [];
      const missing = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('response', response => { if (response.status() >= 400) missing.push(response.url()); });
      await page.goto(origin + prefix);
      await page.waitForFunction(() => window.GameAPI && !GameAPI.queries.persistence().locked);
      const samples = ART.sets.slice().sort((a, b) => b.gender.localeCompare(a.gender));
      await page.evaluate(samples => {
        const grid = document.createElement('div');
        grid.id = 'art-qa-grid';
        grid.style.cssText = 'position:fixed;inset:0 auto auto 0;z-index:99999;display:grid;grid-template-columns:repeat(5,270px);gap:12px;padding:12px;background:#f0ece6;color:#302d31;font:16px sans-serif;';
        window.__artQaJobs = samples.map(set => {
          const catalog = NIE_MANIFEST[set.gender];
          const style = catalog.hairSets.find(style => style.id === set.id);
          const card = document.createElement('div');
          const canvas = document.createElement('canvas');
          canvas.width = 270; canvas.height = 225;
          canvas.style.cssText = 'width:270px;height:225px;display:block;';
          card.appendChild(canvas);
          const title = document.createElement('div');
          title.textContent = set.label + (set.gender === 'b' ? ' · 男' : ' · 女');
          title.style.cssText = 'padding:5px 8px;';
          card.appendChild(title);grid.appendChild(card);
          return { canvas, id: set.id, appearance: { gender: set.gender, parts: {
            hair_hou: style.hou, hair_qian: style.qian, cloth: style.cloth,
            body: 0, mouth: set.mouth - 1, nose: 0, eyes: set.eye - 1,
            deco: style.deco == null ? 0 : style.deco } } };
        });
        document.body.appendChild(grid);
      }, samples);
      await page.waitForFunction(() => window.__artQaJobs.map(job =>
        GameAPI.render.drawCharacterAppearance(job.canvas, job.appearance, { fullPortrait: true })).every(value => value === true));
      await page.locator('#art-qa-grid').screenshot({ path: path.join(EVIDENCE, label + '-all20-in-game.png') });
      const canvases = await page.evaluate(() => window.__artQaJobs.map(job => ({ id: job.id, png: job.canvas.toDataURL() })));
      const hashes = canvases.map(entry => ({ id: entry.id,
        sha256: crypto.createHash('sha256').update(Buffer.from(entry.png.split(',')[1], 'base64')).digest('hex') }));
      if (referenceHashes) assert.deepStrictEqual(hashes, referenceHashes, 'source and shipping game render identical portraits');
      else referenceHashes = hashes;
      await page.evaluate(() => { document.getElementById('art-qa-grid').remove(); delete window.__artQaJobs; });

      const fixedFrame = await page.locator('.preview-wrap').evaluate(wrap => {
        const box = wrap.getBoundingClientRect();
        const card = document.querySelector('.creator-card').getBoundingClientRect();
        return { width: box.width, height: box.height, cardHeight: card.height };
      });
      assert.strictEqual(fixedFrame.width, 180);
      assert.strictEqual(fixedFrame.height, 180);
      // The editor allows independent manual layers, while random NPCs still
      // use complete designs. Frame size cannot change when selecting either.
      for (const set of ART.sets.filter(set => set.gender === 'g')) {
        await page.evaluate(id => {
          const style = NIE_MANIFEST.g.hairSets.find(style => style.id === id);
          let indices = GameAPI.queries.app().appearance.indices;
          const priorRear = indices.hair_hou;
          GameAPI.commands.stepAppearance({ part: 'hair_qian', delta: style.qian - indices.hair_qian });
          indices = GameAPI.queries.app().appearance.indices;
          if (indices.hair_hou !== priorRear) throw Error('front control changed rear selection');
          GameAPI.commands.stepAppearance({ part: 'hair_hou', delta: style.hou - indices.hair_hou });
          indices = GameAPI.queries.app().appearance.indices;
          if (indices.hair_qian !== style.qian) throw Error('rear control changed front selection');
          GameAPI.commands.stepAppearance({ part: 'cloth', delta: style.cloth - indices.cloth });
          XiuxianUi.refresh();
        }, set.id);
        await page.waitForFunction(id => {
          const style = NIE_MANIFEST.g.hairSets.find(style => style.id === id);
          const parts = GameAPI.queries.app().appearance.indices;
          return parts.hair_hou === style.hou && parts.hair_qian === style.qian &&
            parts.cloth === style.cloth && parts.deco === style.deco;
        }, set.id);
        assert.deepStrictEqual(await page.locator('.preview-wrap').evaluate(wrap => {
          const box = wrap.getBoundingClientRect();
          const card = document.querySelector('.creator-card').getBoundingClientRect();
          return { width: box.width, height: box.height, cardHeight: card.height };
        }), fixedFrame, 'old/new hair keeps the preview and editor dimensions fixed');
      }
      await page.evaluate(() => {
        const style = NIE_MANIFEST.g.hairSets.find(style => style.id === 'girl-lingshou-02');
        let parts = GameAPI.queries.app().appearance.indices;
        GameAPI.commands.stepAppearance({ part: 'hair_qian', delta: style.qian - parts.hair_qian });
        parts = GameAPI.queries.app().appearance.indices;
        GameAPI.commands.stepAppearance({ part: 'hair_hou', delta: style.hou - parts.hair_hou });
        parts = GameAPI.queries.app().appearance.indices;
        GameAPI.commands.stepAppearance({ part: 'cloth', delta: style.cloth - parts.cloth });
        XiuxianUi.refresh();
      });
      await page.waitForTimeout(150);
      await page.screenshot({ path: path.join(EVIDENCE, label + '-creator-desktop.png') });
      for (const [width, height] of [[390, 844], [320, 568]]) {
        await page.setViewportSize({ width, height });
        await page.waitForTimeout(100);
        assert.deepStrictEqual(await page.locator('.preview-wrap').evaluate(wrap => {
          const box = wrap.getBoundingClientRect();return [box.width, box.height];
        }), [180, 180], 'mobile crop stays the same for new art');
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const geometry = await page.locator('.creator-card').evaluate(card => {
          const box = card.getBoundingClientRect();
          return { top: box.top, bottom: box.bottom, client: card.clientHeight, scroll: card.scrollHeight };
        });
        assert(geometry.top >= 0 && geometry.bottom <= height + 1, 'creator stays in the viewport with inner scrolling');
        await page.screenshot({ path: path.join(EVIDENCE, label + '-creator-' + width + '.png') });
      }
      // Save a deliberate mix of two different new designs and verify that
      // normalization/reload does not silently restore a matched pair.
      await page.evaluate(() => {
        const wanted = NIE_MANIFEST.g.hairSets[0];
        const current = GameAPI.queries.app().appearance.indices;
        GameAPI.commands.stepAppearance({ part: 'hair_hou', delta: wanted.hou - current.hair_hou });
        XiuxianUi.refresh();
      });
      await page.getByRole('button', { name: '确认创建 · 开始修行' }).click();
      await page.waitForFunction(() => GameAPI.queries.app().phase === 'game');
      const before = await page.evaluate(() => JSON.parse(localStorage.getItem('cloud_save_v1')).appearance);
      await page.reload();
      await page.waitForFunction(() => window.GameAPI && GameAPI.queries.app().phase === 'game' && !GameAPI.queries.persistence().locked);
      const after = await page.evaluate(() => JSON.parse(localStorage.getItem('cloud_save_v1')).appearance);
      assert.deepStrictEqual(after, before, 'new wardrobe and paired hair survive reload');
      await page.waitForFunction(() => XiuxianUi.__pagesReady);
      await page.locator('.nav-item').getByText('设置', { exact: true }).click();
      const femaleDraft = await page.evaluate(() => GameAPI.queries.app().appearance.indices);
      await page.getByRole('button', { name: '男性预览', exact: true }).click();
      await page.waitForFunction(() => GameAPI.queries.app().appearance.gender === 'b');
      await page.getByRole('button', { name: '随机生成', exact: true }).click();
      const maleSamples = ART.sets.filter(set => set.gender === 'b');
      for (const set of maleSamples) {
        await page.evaluate(id => {
          const style = NIE_MANIFEST.b.hairSets.find(style => style.id === id);
          for (const [part, wanted] of [['hair_qian', style.qian], ['hair_hou', style.hou], ['cloth', style.cloth]]) {
            GameAPI.commands.stepAppearance({ part, delta: wanted - GameAPI.queries.app().appearance.indices[part] });
          }
          XiuxianUi.refresh();
        }, set.id);
        await page.waitForFunction(id => {
          const appearance = GameAPI.queries.app().appearance;
          const style = NIE_MANIFEST.b.hairSets.find(style => style.id === id);
          const parts = appearance.indices;
          return parts.hair_hou === style.hou && parts.hair_qian === style.qian && parts.cloth === style.cloth &&
            GameAPI.render.drawCharacterAppearance(document.querySelector('.preview'), {
              gender: 'b', parts
            }) === true;
        }, set.id);
      }
      const maleDraft = await page.evaluate(() => GameAPI.queries.app().appearance.indices);
      await page.getByRole('button', { name: '女性', exact: true }).click();
      assert.deepStrictEqual(await page.evaluate(() => GameAPI.queries.app().appearance.indices), femaleDraft,
        'female draft survives male preview');
      await page.getByRole('button', { name: '男性预览', exact: true }).click();
      assert.deepStrictEqual(await page.evaluate(() => GameAPI.queries.app().appearance.indices), maleDraft,
        'male draft survives gender switches');
      for (const [width, height] of [[1440, 1120], [390, 844], [320, 568]]) {
        await page.setViewportSize({ width, height });
        await page.locator('.creator-card').evaluate(card => { card.scrollTop = 0; });
        await page.waitForTimeout(100);
        assert.deepStrictEqual(await page.locator('.preview-wrap').evaluate(wrap => {
          const box = wrap.getBoundingClientRect(); return [box.width, box.height];
        }), [180, 180], 'male preview keeps the original portrait frame');
        assert(await page.locator('.creator-card').evaluate(card => card.scrollWidth <= card.clientWidth),
          'gender controls fit the narrow editor');
        const femaleButton = await page.getByRole('button', { name: '女性', exact: true }).boundingBox();
        const randomButton = await page.getByRole('button', { name: '随机生成', exact: true }).boundingBox();
        assert(femaleButton.y === randomButton.y || Math.abs(femaleButton.y - randomButton.y) < 6,
          'gender controls stay beside the random button');
        await page.screenshot({ path: path.join(EVIDENCE, label + '-male-editor-' + width + '.png') });
      }
      await page.getByRole('button', { name: '返回游戏', exact: true }).click();
      await page.waitForFunction(() => GameAPI.queries.app().phase === 'game');
      assert.deepStrictEqual(await page.evaluate(() => JSON.parse(localStorage.getItem('cloud_save_v1')).appearance),
        before, 'male preview never replaces the player appearance');
      await page.reload();
      await page.waitForFunction(() => window.GameAPI && GameAPI.queries.app().phase === 'game' && !GameAPI.queries.persistence().locked);
      assert.deepStrictEqual(await page.evaluate(() => JSON.parse(localStorage.getItem('cloud_save_v1')).appearance),
        before, 'player appearance survives reload after male preview');
      await page.setViewportSize({ width: 390, height: 844 });
      await page.waitForFunction(() => XiuxianUi.__pagesReady);
      await page.locator('.nav-item').getByText('关系', { exact: true }).click();
      await page.locator('.person-card').first().waitFor();
      await page.locator('.person-card').first().click();
      await page.locator('.person-modal-canvas').waitFor();
      await page.waitForTimeout(250);
      const npcBox = await page.locator('.person-modal-portrait').boundingBox();
      assert.strictEqual(npcBox.width, npcBox.height, 'NPC details keep their original square frame');
      await page.screenshot({ path: path.join(EVIDENCE, label + '-npc-mobile.png') });
      assert.deepStrictEqual(missing, [], 'no missing art files');
      assert.deepStrictEqual(errors, [], 'no browser errors');
      results.push({ label, portraits: hashes, fixedEditorFrame: fixedFrame,
        independentFrontRearControls: true, mixedHairSaveReload: true,
        femaleCreatorSelections: 10, maleNpcPortraits: 10, maleEditorSelections: 10,
        malePreviewSaveIsolation: true, saveReload: true, errors, missing });
      await context.close();
    }
    fs.writeFileSync(path.join(EVIDENCE, 'browser-verification.json'), JSON.stringify({ results, release: release.zipFile }, null, 2));
    console.log('Browser art check passed: source/package20 portraits identical; creator, male editor preview, mobile, NPC and save/reload passed.');
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
