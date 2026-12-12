'use strict';

const fs = require('fs');
const path = require('path');
const additionsPath = path.join(__dirname, '..', 'NIE', 'character-sets.json');
const additions = fs.existsSync(additionsPath)
  ? JSON.parse(fs.readFileSync(additionsPath, 'utf8')) : null;

function sortByParenNumber(a, b) {
  const na = parseInt((a.match(/\((\d+)\)/) || [])[1] || '0', 10);
  const nb = parseInt((b.match(/\((\d+)\)/) || [])[1] || '0', 10);
  return na - nb;
}

function listFiles(dir, prefix) {
  return fs.readdirSync(dir)
    .filter(function (f) { return f.startsWith(prefix) && f.endsWith('.png'); })
    .sort(sortByParenNumber);
}

function buildCloth(dir, sectSuffix) {
  const generic = listFiles(dir, 'cloth (');
  const sects = ['baicao', 'lingshou', sectSuffix, 'taixuan', 'tiangong'];
  const out = generic.slice();
  sects.forEach(function (s) {
    listFiles(dir, 'cloth_' + s + ' (').forEach(function (f) { out.push(f); });
  });
  return out;
}

function listFaces(dir) {
  const files = fs.readdirSync(dir).filter(function (f) {
    return f.endsWith('.png') && (
      f === 'girl_face.png' ||
      f === 'boy_face.png' ||
      f.startsWith('face (') ||
      f.startsWith('face_') ||
      /_(face|body)\.png$/i.test(f)
    );
  });
  const numbered = files.filter(function (f) {
    return /\(\d+\)/.test(f) || /_\d+\.png$/i.test(f);
  }).sort(sortByParenNumber);
  const singles = files.filter(function (f) {
    return numbered.indexOf(f) < 0;
  }).sort();
  return numbered.concat(singles);
}

function buildGender(folder, sectCloth, gender) {
  const dir = path.join('NIE', folder);
  const scanned = {
    hair_hou: listFiles(dir, 'hair_hou ('),
    cloth: buildCloth(dir, sectCloth),
    body: listFaces(dir),
    mouth: listFiles(dir, 'mouse ('),
    nose: listFiles(dir, 'nose ('),
    eyes: listFiles(dir, 'eye ('),
    hair_qian: listFiles(dir, 'hair_qian ('),
    deco: listFiles(dir, 'deco (')
  };
  if (!additions) return scanned;
  const sets = additions.sets.filter(set => set.gender === gender);
  const addedFiles = new Set(sets.flatMap(set => Object.values(set.files)));
  const original = additions.originalCatalog[gender];
  const catalog = {};
  for (const category of Object.keys(scanned)) {
    // Saved parts use array indices. Existing files must keep their old slots,
    // even when a new numbered sect garment sorts before another sect's files.
    catalog[category] = original[category].slice();
    for (const file of scanned[category]) {
      if (!addedFiles.has(file) && !catalog[category].includes(file)) {
        catalog[category].push(file);
      }
    }
    for (const set of sets) {
      const file = set.files[category];
      if (file && !catalog[category].includes(file)) catalog[category].push(file);
    }
    for (const file of catalog[category]) {
      if (!fs.existsSync(path.join(dir, file))) throw new Error('Missing NIE asset: ' + file);
    }
  }
  catalog.hairSets = sets.map(set => ({
    id: set.id, label: set.label,
    hou: catalog.hair_hou.indexOf(set.files.hair_hou),
    qian: catalog.hair_qian.indexOf(set.files.hair_qian),
    cloth: catalog.cloth.indexOf(set.files.cloth),
    ...(additions.noDecoration && additions.noDecoration[gender]
      ? { deco: catalog.deco.indexOf(additions.noDecoration[gender]) } : {})
  }));
  catalog.layerFrames = {};
  for (const set of sets) {
    for (const category of ['hair_hou', 'hair_qian']) {
      const layer = set.layers[category];
      if (!fs.existsSync(path.join(dir, layer.expanded))) {
        throw new Error('Missing full-crown NIE asset: ' + layer.expanded);
      }
      catalog.layerFrames[set.files[category]] = {
        file: layer.expanded,
        size: additions.expandedSize,
        origin: additions.expandedOrigin
      };
    }
  }
  return catalog;
}

const manifest = {
  b: buildGender('boy', 'qinggong', 'b'),
  g: buildGender('girl', 'qingyin', 'g')
};

const outPath = path.join(__dirname, '..', 'nie-manifest.js');
const lines = [
  '(function(root, factory){',
  '  const m = factory();',
  '  if (typeof module !== \'undefined\' && module.exports) module.exports = m;',
  '  else root.NIE_MANIFEST = m;',
  '})(typeof globalThis !== \'undefined\' ? globalThis : this, function(){',
  '  return ' + JSON.stringify(manifest, null, 1) + ';',
  '});',
  ''
];

fs.writeFileSync(outPath, lines.join('\n'));
console.log('Wrote', outPath);
