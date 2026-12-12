'use strict';

const assert = require('assert');
const { createHarness } = require('./runtime-harness');

const runtime = createHarness({ npcCount: 120 });
const { harness, sandbox, api, clock, controls, store } = runtime;
const state = harness.state;
const npcReference = state.systems.npcs;
const historyReference = state.systems.world.worldEvents;
const inventoryReference = state.player.inventory;
const initial = state.processedThroughMs;
const formationModel = sandbox.Stage2State.normalize({
  player: { inventory: { stacks: { gatheringFormation: 2 } } }
});
assert.strictEqual(formationModel.player.inventory.stacks.gatheringFormation, 2,
  'formation stacks survive combat-equipment instance migration');
harness.__test.advanceRuntime(initial, initial + 80, 'online', null);
assert.strictEqual(state.systems.npcs, npcReference,
  'passive lanes must not copy an unrelated NPC pool each tick');
assert.strictEqual(state.systems.world.worldEvents, historyReference);
assert.strictEqual(state.player.inventory, inventoryReference);

const view = api.queries.app();
assert(Object.isFrozen(view.appearance.indices));
assert.notStrictEqual(view.appearance.indices, state.parts);
assert.throws(() => { view.appearance.indices.cloth = 999; }, TypeError);
assert.notStrictEqual(state.parts.cloth, 999);

for (let index = 0; index < 2; index++) {
  controls.normalizeCalls = 0;
  const writes = controls.primaryWrites;
  assert.strictEqual(harness.persist(clock.now), true);
  assert.strictEqual(controls.normalizeCalls, 1,
    'a save has one full state canonicalization, including repeated saves');
  assert.strictEqual(controls.primaryWrites, writes + 1);
}
assert.strictEqual(state.processedThroughMs, initial + 80,
  'saving never advances the processed watermark without simulation');

const model = sandbox.StateModel.captureRuntime(state, state.processedThroughMs);
const expected = sandbox.SaveSystem.createSnapshot(model, clock.now);
const persisted = JSON.parse(store.get('cloud_save_v1'));
assert.deepStrictEqual(persisted, JSON.parse(JSON.stringify(expected)),
  'runtime save projection equals the full external snapshot boundary');

// Hot progress fields may use the fast path. Edits to identity or nested data must
// still match the full external acceptance boundary, for either storage adapter.
for (const jsonTextStorage of [true, false]) {
  const run = createHarness({ jsonTextStorage });
  assert(run.harness.persist(run.clock.now));
  const person = Object.values(run.harness.state.systems.npcs.records)[0];
  person.name += '甲';
  person.preferences.loveItemIds.push('test-item', 'another-item', 'overflow');
  person.ageRemainderSeconds += 2;
  person.cultivation += 3;
  const candidate = run.sandbox.StateModel.captureRuntime(run.harness.state, run.clock.now);
  const canonical = run.sandbox.SaveSystem.createSnapshot(candidate, run.clock.now);
  assert(run.harness.persist(run.clock.now));
  assert.deepStrictEqual(JSON.parse(run.store.get('cloud_save_v1')), JSON.parse(JSON.stringify(canonical)));
}

const exploration = createHarness();
const action = exploration.api.queries.gatherPage('采药').explore;
assert(exploration.api.commands.startAction({ key: action.actionKey }).ok);
const commandWrites = exploration.controls.primaryWrites;
const until = exploration.clock.now + action.durationSeconds * 1000;
while (exploration.clock.now < until) {
  exploration.clock.now = Math.min(until, exploration.clock.now + 500);
  assert(exploration.harness.__test.runRuntimeFrame(exploration.clock.now));
}
assert(exploration.api.queries.gatherPage('采药').resources.length > 0);
const credited = exploration.api.queries.top().xiwei;
assert(credited > 0);
assert.strictEqual(exploration.controls.primaryWrites, commandWrites, 'mid-run discovery waits for its checkpoint');
assert(exploration.harness.__test.handleVisibilityChange(true, exploration.clock.now));
assert(exploration.controls.primaryWrites > commandWrites);
const onDisk = JSON.parse(exploration.store.get('cloud_save_v1'));
assert.strictEqual(onDisk.player.breakthrough.cultivation, credited);
assert.strictEqual(onDisk.processedThroughMs, exploration.clock.now);
exploration.clock.now += 1000;
exploration.harness.__test.advanceHidden(exploration.clock.now);
const hiddenWrites = exploration.controls.primaryWrites;
assert(exploration.harness.__test.flushLifecycle(exploration.clock.now));
assert.strictEqual(JSON.parse(exploration.store.get('cloud_save_v1')).processedThroughMs, exploration.clock.now);
assert(exploration.harness.__test.flushLifecycle(exploration.clock.now));
assert.strictEqual(exploration.controls.primaryWrites, hiddenWrites + 1, 'pagehide saves new background ticks once');

// The backup may succeed and the primary fail. Retrying must apply the candidate once.
const torn = createHarness();
assert(torn.harness.persist(torn.clock.now));
const persistedBefore = torn.store.get('cloud_save_v1');
const put = torn.store.set.bind(torn.store);
torn.store.set = (name, value) => {
  if (name === 'cloud_save_v1') throw new Error('primary full');
  return put(name, value);
};
assert.strictEqual(torn.api.commands.startAction({ key: action.actionKey }).ok, false);
assert.strictEqual(torn.store.get('cloud_save_v1'), persistedBefore);
assert.strictEqual(torn.store.get('cloud_save_v1_backup'), persistedBefore);
torn.store.set = put;
assert(torn.harness.commands.retryPersistence());
assert.strictEqual(JSON.parse(torn.store.get('cloud_save_v1')).current.key, action.actionKey);

const resume = createHarness();
const start = resume.clock.now;
assert(resume.harness.__test.handleVisibilityChange(true, start));
resume.clock.now += 600000;
const pendingBefore = resume.harness.state.pendingOfflineReports.length;
assert(resume.harness.__test.handleVisibilityChange(false, resume.clock.now));
assert(resume.harness.state.catchingUp);
assert(resume.api.queries.persistence().locked);
assert.strictEqual(resume.harness.state.processedThroughMs, start,
  'long resume returns before synchronous whole-interval simulation');
let slices = 0;
while (resume.harness.state.catchingUp && slices < 1000) {
  resume.harness.__test.stepCatchup();
  slices++;
}
assert(slices > 1 && slices < 1000);
assert.strictEqual(resume.harness.state.processedThroughMs, resume.clock.now);
assert.strictEqual(resume.harness.state.pendingOfflineReports.length, pendingBefore,
  'page resume does not create reload-only offline reward dialogs');
const saved = resume.store.get('cloud_save_v1');
resume.harness.__test.handleVisibilityChange(false, resume.clock.now);
assert.strictEqual(resume.store.get('cloud_save_v1'), saved,
  'repeated visibility events do not duplicate catch-up');

const failed = createHarness();
const checkpoint = failed.clock.now;
failed.harness.__test.handleVisibilityChange(true, checkpoint);
failed.clock.now += 60000;
failed.harness.__test.handleVisibilityChange(false, failed.clock.now);
failed.controls.saveMode = 'false';
while (failed.harness.state.catchingUp) failed.harness.__test.stepCatchup();
assert.strictEqual(failed.harness.state.processedThroughMs, checkpoint);
assert(failed.api.queries.persistence().locked);
failed.controls.saveMode = 'ok';
assert.strictEqual(failed.harness.commands.retryPersistence(), true);
assert.strictEqual(failed.harness.state.processedThroughMs, failed.clock.now);
assert.strictEqual(failed.api.queries.persistence().locked, false);

const future = JSON.parse(store.get('cloud_save_v1'));
future.schemaVersion = 99;
store.set('cloud_save_v1_backup', JSON.stringify(future));
assert.strictEqual(harness.persist(clock.now), false,
  'cached previous snapshots cannot bypass future-version write protection');
assert(api.queries.persistence().locked);

const chunked = createHarness({ captureTimers: true });
chunked.evaluate(`
  globalThis.__GAME_TEST_HARNESS_REQUEST__ = false;
  globalThis.__monthCaps = [];
  const originalAdvance = Simulation.advance;
  Simulation = Object.freeze(Object.assign({}, Simulation, {
    advance: function (model, seconds, options) {
      __monthCaps.push(options.offlineMonthCap);
      return originalAdvance(model, seconds, options);
    }
  }));
  scheduleStartupOfflineSettle(StateModel.captureRuntime(state, state.processedThroughMs),
    state.processedThroughMs + 60 * 180 * 1000);
`);
let tasks = 0;
while (chunked.scheduledTasks.length && tasks++ < 1000) chunked.scheduledTasks.shift()();
assert(tasks < 1000 && !chunked.harness.state.settlingOffline);
const caps = chunked.sandbox.__monthCaps;
assert(caps.length > 2 && caps[0] === 48 && caps.includes(0));
assert(caps.every((cap, index) => index === 0 || cap <= caps[index - 1]),
  'world-month budget is carried across offline slices, never reset per slice');
assert.strictEqual(chunked.harness.state.processedThroughMs,
  chunked.clock.now + 60 * 180 * 1000);
console.log('Runtime ownership, canonical saves and sliced resume self-test passed');
