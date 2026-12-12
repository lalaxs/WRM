'use strict';

const assert = require('assert');
const GameAppearance = require('../game-appearance.js');
const NIE = require('../nie-manifest.js');
const HairRules = require('../nie-hair-rules.js').create(NIE);
const installed = require('../NIE/character-sets.json');

const CATS = [
  'hair_hou', 'cloth', 'body', 'mouth', 'nose', 'eyes', 'hair_qian', 'deco'
];

function createAppearance() {
  return GameAppearance.create({ NIE, HairRules, CATS });
}

const appearance = createAppearance();
const reloadedAppearance = createAppearance();
const coverage = {};

for (const gender of ['male', 'female']) {
  const key = gender === 'male' ? 'b' : 'g';
  const catalog = NIE[key];
  const front = new Set();
  const back = new Set();
  const pairs = new Set();
  const outfits = new Set();

  for (let index = 0; index < 2000; index++) {
    const seed = 'npc-' + index;
    const portrait = appearance.randomNieParts(seed, gender);
    const parts = portrait.parts;
    assert.strictEqual(portrait.gender, key);
    assert.deepStrictEqual(
      reloadedAppearance.randomNieParts(seed, gender),
      portrait,
      'same NPC keeps the same portrait across renderer instances'
    );
    for (const category of CATS) {
      const count = catalog[category].length;
      assert.ok(Number.isInteger(parts[category]));
      assert.ok(
        parts[category] >= 0 && parts[category] < Math.max(1, count),
        gender + ' ' + category + ' stays within its asset catalog'
      );
    }
    assert.ok(
      HairRules.isValidPair(key, parts.hair_hou, parts.hair_qian),
      'NPC hair respects exclusive front/back pairing rules'
    );
    const design = catalog.hairSets.find(set => set.hou === parts.hair_hou || set.qian === parts.hair_qian);
    if (design) {
      assert.strictEqual(parts.hair_hou, design.hou, 'NPC randomization keeps complete new designs');
      assert.strictEqual(parts.hair_qian, design.qian, 'NPC randomization pairs layers independently of editor rules');
    }
    front.add(parts.hair_qian);
    back.add(parts.hair_hou);
    pairs.add(parts.hair_hou + ':' + parts.hair_qian);
    outfits.add(parts.cloth);
  }

  assert.strictEqual(front.size, catalog.hair_qian.length,
    gender + ' NPCs can use every front hairstyle');
  assert.strictEqual(back.size, catalog.hair_hou.length,
    gender + ' NPCs can use every back hairstyle');
  assert.ok(pairs.size > 1, gender + ' NPC hairstyles vary across seeds');
  assert.strictEqual(outfits.size, catalog.cloth.length,
    gender + ' NPCs can use every old and newly added outfit');
  coverage[gender] = { front: front.size, back: back.size, pairs: pairs.size, outfits: outfits.size };
}

// Preserve the original fixture contract against its original catalog. Adding
// clothes/decorations legitimately grows those rolls; facial identity must not
// change when those catalogs grow or the hairstyle pairing changes.
const legacy = GameAppearance.create({ NIE: installed.originalCatalog, HairRules, CATS });
const fixtures = [
  ['male', 'npc-0', { cloth: 11, body: 0, mouth: 0, nose: 1, eyes: 4, deco: 0 }],
  ['male', 'npc-1', { cloth: 21, body: 0, mouth: 0, nose: 0, eyes: 1, deco: 0 }],
  ['female', 'npc-0', { cloth: 8, body: 0, mouth: 1, nose: 0, eyes: 1, deco: 0 }],
  ['female', 'npc-1', { cloth: 6, body: 0, mouth: 0, nose: 1, eyes: 0, deco: 1 }]
];
for (const [gender, seed, expected] of fixtures) {
  const parts = legacy.randomNieParts(seed, gender).parts;
  const { hair_hou, hair_qian, ...otherParts } = parts;
  assert.deepStrictEqual(otherParts, expected,
    'original catalog retains its previous seeded appearance');
  const current = appearance.randomNieParts(seed, gender).parts;
  for (const category of ['body', 'mouth', 'nose', 'eyes']) {
    assert.strictEqual(current[category], expected[category],
      'expanded wardrobe preserves NPC facial identity: ' + category);
  }
}

console.log('NPC appearance selftest passed: 4000 seeded portraits');
console.log(JSON.stringify(coverage));
