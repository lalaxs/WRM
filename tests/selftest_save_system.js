'use strict';

const assert = require('assert');
const { createHarness } = require('./runtime-harness');
const { sandbox, harness, clock } = createHarness();
const Saves = sandbox.SaveSystem;
const input = harness.__test.snapshotModel();
const initial = Saves.createSnapshot(input, clock.now);

function adapter(primary, backup) {
  const data = new Map();
  if (primary) data.set(Saves.SNAPSHOT_KEY, JSON.stringify(primary));
  if (backup) data.set(Saves.BACKUP_KEY, JSON.stringify(backup));
  return {
    data, failKey: null,
    load(key) { return data.has(key) ? JSON.parse(data.get(key)) : null; },
    save(key, value) {
      if (this.failKey === key) return false;
      data.set(key, JSON.stringify(value));
      return true;
    }
  };
}

const storage = adapter();
assert(Saves.save(storage, input, clock.now));
const loaded = Saves.load(storage, clock.now);
assert.strictEqual(loaded.snapshot.schemaVersion, 5);
assert.strictEqual(loaded.snapshot.rngState, input.rngState);
assert.strictEqual(loaded.snapshot.processedThroughMs, input.processedThroughMs);
loaded.snapshot.player.name = 'detached';
assert.notStrictEqual(storage.load(Saves.SNAPSHOT_KEY).player.name, 'detached');

const second = JSON.parse(JSON.stringify(input));
second.player.lingshi += 10;
assert(Saves.save(storage, second, clock.now));
assert.strictEqual(storage.load(Saves.BACKUP_KEY).player.lingshi, input.player.lingshi);
assert.strictEqual(storage.load(Saves.SNAPSHOT_KEY).player.lingshi, second.player.lingshi);

// Runtime command reports include extra combat/social fields. Persist them in
// the same schema as ordinary saves so reloading accepts the primary snapshot.
const commandInput = JSON.parse(JSON.stringify(second));
commandInput.reportArchive = [sandbox.SimulationReport.create({
  source: 'command', fromMs: clock.now, toMs: clock.now,
  actionKey: 'command:attemptBreakthrough'
})];
commandInput.player.breakthrough.cultivation = 37;
assert(Saves.commitRuntime(storage, commandInput, clock.now));
const commandReload = Saves.load(storage, clock.now);
assert.strictEqual(commandReload.source, 'snapshot');
assert.strictEqual(commandReload.needsRepair, false);
assert.strictEqual(commandReload.snapshot.player.breakthrough.cultivation, 37);
assert.strictEqual(commandReload.snapshot.reportArchive.length, 1);
assert.deepStrictEqual(storage.load(Saves.SNAPSHOT_KEY),
  JSON.parse(JSON.stringify(Saves.createSnapshot(commandInput, clock.now))));

const checkpoint = storage.data.get(Saves.SNAPSHOT_KEY);
for (const key of [Saves.SNAPSHOT_KEY, Saves.BACKUP_KEY]) {
  storage.failKey = key;
  assert.strictEqual(Saves.save(storage, input, clock.now), false);
  assert.strictEqual(storage.data.get(Saves.SNAPSHOT_KEY), checkpoint);
}

const corrupted = adapter(null, initial);
corrupted.data.set(Saves.SNAPSHOT_KEY, '{broken-json');
const recovered = Saves.load(corrupted, clock.now);
assert(recovered.needsRepair);
assert.strictEqual(recovered.snapshot.player.name, initial.player.name);

for (const target of ['primary', 'backup']) {
  const future = { ...initial, schemaVersion: 99 };
  const protectedStore = adapter(target === 'primary' ? future : initial,
    target === 'backup' ? future : initial);
  const before = Array.from(protectedStore.data);
  assert(Saves.load(protectedStore, clock.now).writeProtected);
  assert.strictEqual(Saves.save(protectedStore, input, clock.now), false);
  assert.deepStrictEqual(Array.from(protectedStore.data), before);
}
const obsolete = adapter({ ...initial, schemaVersion: 4 });
assert.strictEqual(Saves.load(obsolete, clock.now).snapshot.created, false);

const textSlots = new Map();
const small = JSON.stringify(initial);
const larger = JSON.stringify({ ...initial, player: { ...initial.player, name: '修'.repeat(80) } });
textSlots.set(Saves.SNAPSHOT_KEY, larger);
textSlots.set(Saves.BACKUP_KEY, small);
const textStore = { jsonTextStorage: true, readSaveText: key => textSlots.get(key) ?? null,
  writeSaveText(key, value) { textSlots.set(key, value); } };
for (const key of [Saves.SNAPSHOT_KEY, Saves.BACKUP_KEY]) {
  assert.throws(() => Saves.load({ ...textStore, readSaveText(name) {
    if (name === key) throw Error('storage unavailable');
    return textStore.readSaveText(name);
  } }, clock.now), /storage unavailable/);
}
for (const fullAt of [Saves.SNAPSHOT_KEY, Saves.BACKUP_KEY]) {
  textSlots.set(Saves.SNAPSHOT_KEY, larger);
  textSlots.set(Saves.BACKUP_KEY, small);
  const limited = { ...textStore, writeSaveText(key, value) {
    if (key === fullAt && (key === Saves.BACKUP_KEY ? value.length > small.length :
        textSlots.get(Saves.BACKUP_KEY).length > small.length)) {
      throw Object.assign(Error('full'), { name: 'QuotaExceededError' });
    }
    textStore.writeSaveText(key, value);
  } };
  assert(Saves.commitRuntime(limited, second, clock.now), 'new primary fits beside the previous valid backup');
  assert.strictEqual(Saves.load(limited, clock.now).snapshot.player.lingshi, second.player.lingshi);
  assert.strictEqual(textSlots.get(Saves.BACKUP_KEY), small);
}
textSlots.set(Saves.SNAPSHOT_KEY, '{truncated');
assert.strictEqual(Saves.load(textStore, clock.now).source, 'backup');
textSlots.set(Saves.BACKUP_KEY, '{"schemaVersion":5}');
assert.throws(() => Saves.load(textStore, clock.now), error => error.code === 'invalid-checkpoints');
assert.strictEqual(textSlots.get(Saves.SNAPSHOT_KEY), '{truncated');
textSlots.clear();
textSlots.set(Saves.SNAPSHOT_KEY, JSON.stringify({ schemaVersion: 4 }));
assert.strictEqual(Saves.load(textStore, clock.now).source, 'empty');
console.log('Save round trip, backup, corrupt-data recovery and version protection passed');
