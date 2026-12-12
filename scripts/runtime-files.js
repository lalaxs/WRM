'use strict';

const path = require('path');
const Runtime = require('../runtime-modules');
const portraits = require('../nie-manifest');
const { listFiles } = require('./files');

const SOURCE_ROOT = path.resolve(__dirname, '..');
// Native crops stay in the art repository. The renderer uses the expanded
// source for these exact catalog entries in both square and full portraits.
const unusedCrops = new Set();
for (const [gender, folder] of [['g', 'girl'], ['b', 'boy']]) {
  for (const name of Object.keys(portraits[gender].layerFrames || {})) {
    unusedCrops.add('NIE/' + folder + '/' + name);
  }
}
const RUNTIME_FILES = Runtime.buildPackageFiles(directory =>
  listFiles(path.join(SOURCE_ROOT, directory))
    .filter(file => /\.(png|jpe?g|webp|gif|svg|json)$/i.test(file))
    .map(file => directory + '/' + file)
    .filter(file => !unusedCrops.has(file)));

module.exports = { SOURCE_ROOT, RUNTIME_FILES };
