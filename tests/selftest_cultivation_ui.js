'use strict';

const assert = require('assert');
const { createRuntime, firstClass } = require('./dom-harness');

const NOW = 1735689600000;
const store = {};
const runtime = createRuntime(store, NOW, null, true, {
  requestTestHarness: true
});
const { api, ui, root, sandbox } = runtime;
const harness = sandbox.__GameTestHarness;
const realms = sandbox.RealmContent;

assert(api.commands.confirmCreate().ok);

function assertProgress(realmName, cultivation, need, canBreak) {
  ui.renderGame(true);
  const top = api.queries.top();
  assert.strictEqual(top.realm, realmName);
  assert.strictEqual(top.xiwei, cultivation);
  assert.strictEqual(top.need, need);
  assert.strictEqual(top.canBreak, canBreak);
  assert.strictEqual(firstClass(root, 'exp-text').textContent,
    cultivation + '/' + need);
  const width = parseFloat(firstClass(root, 'exp-fill').style.width);
  assert(Number.isFinite(width) && width >= 0 && width <= 100,
    'cultivation bar always has a finite percentage');
  assert(Math.abs(width - Math.min(1, cultivation / (need || 1)) * 100) < 1e-9);
}

// New players omit the obsolete xiwei field after canonical normalization.
assertProgress('练气一层', 0, 100, false);
harness.state.player.breakthrough.cultivation = 37;
assertProgress('练气一层', 37, 100, false);

// Canonical progress wins even when the legacy aliases are stale.
for (const realm of Object.values(realms.REALMS)) {
  const transition = realms.getTransition(realm.id);
  const need = transition ? transition.cultivationNeed : 0;
  const player = harness.state.player;
  player.breakthrough.realmId = realm.id;
  player.breakthrough.cultivation = need / 2;
  player.realmStage = 0;
  player.realm = '练气一层';
  player.xiwei = 999999;
  assertProgress(realm.name, need / 2, need, false);
}

// The top button follows the same permanent gate as the breakthrough dialog;
// pills are optional, and reaching the final realm offers no further attempt.
let player = harness.state.player;
const foundation = realms.getTransition('foundation');
player.breakthrough.realmId = 'foundation';
player.breakthrough.cultivation = foundation.cultivationNeed;
assertProgress('筑基', 6000, 6000, false);
player.combatProgress.completedGates[foundation.gate.id] = true;
assert.strictEqual(api.queries.breakthrough().ready, true);
assertProgress('筑基', 6000, 6000, true);
player.breakthrough.cultivation = 7500;
assertProgress('筑基', 7500, 6000, true);

// A real breakthrough clears cultivation and switches the next threshold.
const qi2 = realms.getTransition('qi-2');
player.breakthrough.realmId = 'qi-2';
player.breakthrough.cultivation = qi2.cultivationNeed;
player.combatProgress.completedGates[qi2.gate.id] = true;
assertProgress('练气二层', 250, 250, true);
const result = api.commands.attemptBreakthrough({ pillItemId: null, quantity: 0 });
assert(result.ok && result.changed);
assertProgress('练气三层', 0, 450, false);

// Reloading preserves the canonical values and keeps the displayed bar valid.
const reopened = createRuntime(store, NOW, null, true);
reopened.ui.renderGame(true);
assert.strictEqual(reopened.api.queries.top().realm, '练气三层');
assert.strictEqual(reopened.api.queries.top().xiwei, 0);
assert.strictEqual(reopened.api.queries.top().need, 450);
assert.strictEqual(firstClass(reopened.root, 'exp-text').textContent, '0/450');
assert.strictEqual(firstClass(reopened.root, 'exp-fill').style.width, '0%');

console.log('Cultivation HUD: new game, live progress, all realms, gates, breakthrough and reload passed');
