'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const NIE = require('../nie-manifest');
const HairRules = require('../nie-hair-rules').create(NIE);
const Appearance = require('../game-appearance');
const installed = require('../NIE/character-sets.json');
const thumbnails = require('../nie-thumbnail-manifest');
const ROOT = path.resolve(__dirname, '..');
const CATS = ['hair_hou', 'cloth', 'body', 'mouth', 'nose', 'eyes', 'hair_qian', 'deco'];
let files = 0;

assert.strictEqual(installed.sets.length, 20);
for (const gender of ['b', 'g']) {
  const catalog = NIE[gender];
  for (const category of CATS) {
    const original = installed.originalCatalog[gender][category];
    assert.deepStrictEqual(catalog[category].slice(0, original.length), original,
      'existing saved indices retain their filenames: ' + gender + '/' + category);
  }
  assert.strictEqual(catalog.hairSets.length, 10);
  for (const set of catalog.hairSets) {
    assert(HairRules.isValidPair(gender, set.hou, set.qian));
    const picked = HairRules.stepHairPart(gender, { hair_hou: 1, hair_qian: 1, deco: 0 },
      'hair_qian', set.qian - 1, catalog.hair_qian.length);
    assert.strictEqual(picked.hair_hou, 1, 'changing front hair leaves the rear selection unchanged');
    assert.strictEqual(picked.hair_qian, set.qian);
    const rearPicked = HairRules.stepHairPart(gender, picked, 'hair_hou',
      set.hou - picked.hair_hou, catalog.hair_hou.length);
    assert.strictEqual(rearPicked.hair_qian, set.qian,
      'changing rear hair leaves the front selection unchanged');
    assert.strictEqual(rearPicked.hair_hou, set.hou);
    for (let index = 0; index < catalog.hair_hou.length; index++) {
      assert.strictEqual(HairRules.isValidPair(gender, index, set.qian), !(gender === 'b' && index === 0),
        'new front hair can mix with every rear except the pre-existing white-only male set');
    }
    if (gender === 'g') {
      assert.strictEqual(picked.deco, set.deco, 'new hair starts without unrelated old ornaments');
      assert.strictEqual(HairRules.normalizeHairParts(gender,
        { hair_hou: set.hou, hair_qian: set.qian, deco: 0 }).deco, 0,
      'explicitly selected decorations survive normalization/load');
    }
  }
  const mix = { hair_hou: catalog.hairSets[0].hou, hair_qian: catalog.hairSets[1].qian, deco: 0 };
  assert.deepStrictEqual(HairRules.normalizeHairParts(gender, mix), mix,
    'a saved manual mix is not forced back into a complete design');
}
for (const set of installed.sets) {
  const folder = set.gender === 'b' ? 'boy' : 'girl';
  for (const [part, layer] of Object.entries(set.layers)) {
    const bytes = fs.readFileSync(path.join(ROOT, 'NIE', folder, layer.file));
    assert.strictEqual(bytes.readUInt32BE(16), 360);
    assert.strictEqual(bytes.readUInt32BE(20), 360);
    assert.strictEqual(bytes[25], 6, 'native PNG has RGBA channels');
    assert.strictEqual(crypto.createHash('sha256').update(bytes).digest('hex'), layer.sha256);
    if (part !== 'cloth') {
      const full = fs.readFileSync(path.join(ROOT, 'NIE', folder, layer.expanded));
      assert.strictEqual(full.readUInt32BE(16), 540);
      assert.strictEqual(full.readUInt32BE(20), 450);
      assert.strictEqual(crypto.createHash('sha256').update(full).digest('hex'), layer.expandedSha256);
    }
    files++;
  }
}
assert.strictEqual(files, 60);

for (const gender of ['b', 'g']) {
  const sheet = thumbnails[gender];
  const [file, version] = sheet.file.split('?v=');
  const bytes = fs.readFileSync(path.join(ROOT, file));
  assert.strictEqual(crypto.createHash('sha256').update(bytes).digest('hex').slice(0, 12), version);
  const hash = crypto.createHash('sha256');
  const folder = path.join(ROOT, 'NIE', gender === 'g' ? 'girl' : 'boy');
  function checkSprite(key, source) {
    const png = fs.readFileSync(source);
    const [x, y, w, h, left, top, fullW, fullH] = sheet.frames[key];
    assert(x >= 0 && y >= 0 && x + w <= sheet.size[0] && y + h <= sheet.size[1]);
    assert(left >= 0 && top >= 0 && left + w <= fullW && top + h <= fullH);
    assert.strictEqual(fullW * 2, png.readUInt32BE(16));
    assert.strictEqual(fullH * 2, png.readUInt32BE(20));
    hash.update(key + '\0').update(png);
  }
  for (const category of CATS) {
    NIE[gender][category].forEach((name, index) => {
      const frame = NIE[gender].layerFrames[name];
      checkSprite(category + '/' + index, path.join(folder, frame ? frame.file : name));
    });
  }
  const lineageDir = path.join(ROOT, 'NIE', 'lineages', gender);
  for (const name of fs.readdirSync(lineageDir).filter(name => name.endsWith('.png')).sort()) {
    checkSprite('lineage/' + name.slice(0, -4), path.join(lineageDir, name));
  }
  assert.strictEqual(hash.digest('hex'), sheet.sourceHash, 'rebuild the thumbnail sheets after changing source art');
}

function canvas(width = 300, height = 300) {
  const context = { calls: [], clearRect() {}, setTransform() {},
    drawImage(...args) { this.calls.push(args); } };
  return { width, height, clientWidth: width, clientHeight: height,
    context, getContext() { return context; } };
}
const sourceCanvases = [];
const state = { gender: 'g', parts: { hair_hou: 1, hair_qian: 1, cloth: 0,
  body: 0, mouth: 0, nose: 0, eyes: 0, deco: 0 }, dirty: true };
const app = Appearance.create({ NIE, HairRules, CATS, state, ASSET_BASE: '', encodeURIComponent,
  Platform: { createCanvas() { const c = canvas(); sourceCanvases.push(c); return c; },
    createImage() { return { complete: true, set src(value) { this.srcPath = value; } }; } } });
assert.strictEqual(app.portraitLayout().expanded, false);
const legacyPreview = canvas(180, 180);
app.drawCharacter(legacyPreview);
assert.deepStrictEqual(legacyPreview.context.calls.at(-1).slice(1), [0, 0, 300, 300, 0, 0, 180, 180]);
const style = NIE.g.hairSets[8];
state.parts.hair_hou = style.hou;
state.parts.hair_qian = style.qian;
state.parts.cloth = style.cloth;
state.parts.deco = style.deco;
const parts = { gender: 'g', parts: state.parts };
assert.deepStrictEqual(app.portraitLayout(parts),
  { width: 540, height: 450, originX: 90, originY: 90, expanded: true });
app.composite();
const face = sourceCanvases[0].context.calls.filter(call => call[0].srcPath.includes('girl_face')).at(-1);
assert.deepStrictEqual(face.slice(1), [75, 75, 300, 300],
  'padding translates the whole portrait; original face stays at the native300/360 scale');
const newPreview = canvas(180, 180);
app.drawCharacter(newPreview);
assert.deepStrictEqual(newPreview.context.calls.at(-1).slice(1), [75, 75, 300, 300, 0, 0, 180, 180],
  'new and old hairstyles share the same fixed editor crop and display size');
const full = canvas(270, 225);
assert.strictEqual(app.drawCharacterAppearance(full, parts, { fullPortrait: true }), true);
assert.deepStrictEqual(full.context.calls.at(-1).slice(1), [0, 0, 450, 375, 0, 0, 270, 225]);
const thumb = canvas(64, 64);
app.drawCharacterAppearance(thumb, parts);
assert.deepStrictEqual(thumb.context.calls.at(-1).slice(1), [75, 75, 300, 300, 0, 0, 64, 64],
  'small avatars retain their existing face scale and framing');
const detail = canvas(132, 165);
app.drawCharacterAppearance(detail, parts, { verticalPortrait: true });
assert.deepStrictEqual(detail.context.calls.at(-1).slice(1), [75, 0, 300, 375, 0, 0, 132, 165]);

// Stress the same render entry used by the relationship cards. Count pixels
// still owned by the renderer, including in-flight image loads and scratch space.
const images = [], surfaces = [];
const stress = Appearance.create({ NIE, HairRules, CATS, state, ASSET_BASE: '', encodeURIComponent,
  Platform: {
    createImage() {
      const img = { complete: false, naturalWidth: 0, removeAttribute() { this.src = ''; } };
      images.push(img);
      return img;
    },
    createCanvas() { const c = canvas(); surfaces.push(c); return c; }
  } });
const target = canvas(76, 76);
for (let i = 0; i < 160; i++) {
  const look = stress.randomNieParts('stress-' + i, i % 2 ? 'male' : 'female');
  look.speciesId = ['human', 'dragon', 'fox'][i % 3];
  stress.drawCharacterAppearance(target, look);
  const count = surfaces.length;
  stress.drawCharacterAppearance(target, look);
  assert.strictEqual(surfaces.length, count, 'incomplete retries reuse the scratch canvas');
  for (const image of images) {
    if (image.src && !image.complete) { image.complete = true; image.naturalWidth = 360; }
  }
  assert.strictEqual(stress.drawCharacterAppearance(target, look), true);
  const layerBytes = images.filter(image => image.src).reduce((sum, image) =>
    sum + (image.src.includes('expanded') ? 540 * 450 : 360 * 360) * 4, 0);
  assert(layerBytes <= 24 * 1024 * 1024);
  assert(surfaces.reduce((sum, c) => sum + c.width * c.height * 4, 0) <= 10 * 1024 * 1024);
}
assert(surfaces.some(c => c.width === 0));
stress.releaseCaches();
stress.releaseCaches();
assert(images.every(image => !image.src));
assert(surfaces.every(c => c.width === 0 && c.height === 0));
assert.strictEqual(stress.drawCharacterAppearance(target, parts), false);
images.filter(image => image.src).forEach(image => { image.complete = true; });
assert.strictEqual(stress.drawCharacterAppearance(target, parts), false, 'broken images cannot finish a portrait');
images.filter(image => image.src).forEach(image => { image.naturalWidth = 360; });
assert.strictEqual(stress.drawCharacterAppearance(target, parts), true, 'released portraits reload on demand');
const requested = [];
const cards = Appearance.create({ NIE, HairRules, CATS, state, thumbnails, ASSET_BASE: '', encodeURIComponent,
  Platform: { createCanvas: canvas, createImage() {
    return { complete: true, set src(url) { requested.push(url); } };
  } } });
for (let i = 0; i < 100; i++) {
  const look = cards.randomNieParts('card-' + i, i % 2 ? 'male' : 'female');
  look.speciesId = 'dragon';
  assert.strictEqual(cards.drawCharacterAppearance(target, look, { cssWidth: 76, cssHeight: 76 }), true);
}
assert.deepStrictEqual(requested.slice().sort(), [thumbnails.g.file, thumbnails.b.file].sort());
assert.strictEqual(cards.drawCharacterAppearance(detail, parts, { cssWidth: 132, cssHeight: 132 }), true);
assert(requested.some(url => url.includes('/expanded/')), 'detail view still uses full resolution');
console.log('Character art:20 sets/60 native layers, independent front/rear selection and fixed-size native framing passed.');
