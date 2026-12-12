'use strict';

const assert = require('node:assert/strict');
const { createHarness } = require('./runtime-harness');

function advance(run, seconds, source = 'online') {
  const from = run.harness.state.processedThroughMs;
  run.clock.now = from + seconds * 1000;
  return run.harness.__test.advanceRuntime(from, run.clock.now, source, 43200);
}

const run = createHarness();
const { api, harness } = run;
const friend = api.queries.relationships().people[0].npcId;
assert(api.commands.startSocial({ npcId: friend, interactionId: 'talk' }).ok);
assert.equal(advance(run, 120).gains.cultivation, 2);
assert.equal(api.queries.top().xiwei, 2);
assert(api.commands.startAction({ key: 'gather:explore:herb' }).ok);
const explore = advance(run, api.queries.gatherPage('采药').explore.durationSeconds);
const herb = api.queries.gatherPage('采药').resources[0];
assert(api.commands.startAction({ key: herb.actionKey }).ok);
const collected = advance(run, herb.durationSeconds);
assert(explore.gains.cultivation > 0 && collected.gains.cultivation > 0);
const earned = 2 + explore.gains.cultivation + collected.gains.cultivation;
assert.equal(api.queries.top().xiwei, earned);
assert(harness.persist(run.clock.now));
assert.equal(run.sandbox.SaveSystem.load(run.sandbox.Platform, run.clock.now)
  .snapshot.player.breakthrough.cultivation, earned);

for (const source of ['online', 'offline']) {
  const life = createHarness();
  const model = life.harness.__test.snapshotModel();
  const child = Object.values(model.systems.npcs.records)[0];
  Object.assign(child, { ageYears: 17, ageRemainderSeconds: 43199, lifeStage: 'child' });
  model.systems.lineage.descendants[child.id] = { npcId: child.id, bornAt: 0, adultAt: null };
  life.harness.__test.replaceModel(model);
  const report = advance(life, 2, source);
  const state = life.harness.state;
  assert.deepEqual(Array.from(report.lifecycle.adulthood), [child.id]);
  assert.equal(state.systems.npcs.records[child.id].lifeStage, 'adult');
  assert(state.systems.npcs.activeIds.concat(state.systems.npcs.backgroundIds).includes(child.id));
  assert(life.harness.persist(life.clock.now));
}

const birth = createHarness();
const birthState = birth.harness.state;
birthState.systems.lineage.rituals.push({
  id: 'ritual-1', status: 'active', playerLifeId: 'life-1',
  partnerNpcId: Object.keys(birthState.systems.npcs.records)[0]
});
birthState.systems.parallel.jobs.push({
  id: 'birth-test', kind: 'lineageRitual', ritualId: 'ritual-1',
  remainingSeconds: 90, totalSeconds: 90, label: '孕育后嗣'
});
const birthReport = advance(birth, 120, 'offline');
assert.equal(birthReport.lifecycle.births.length, 1);
const newborn = birthState.systems.npcs.records[birthReport.lifecycle.births[0].npcId];
assert.equal(newborn.ageYears, 0);
assert.equal(newborn.ageRemainderSeconds, 30, 'newborn accrues only time after the birth boundary');

const offline = createHarness();
const person = Object.values(offline.harness.state.systems.npcs.records)[0];
const ageInSeconds = npc => npc.ageYears * 43200 + npc.ageRemainderSeconds;
const before = ageInSeconds(person);
advance(offline, 43200, 'offline');
assert.equal(ageInSeconds(offline.harness.state.systems.npcs.records[person.id]) - before, 43200);

const calendar = createHarness();
Object.assign(calendar.harness.state.systems.world.calendar, { year: 341, month: 12 });
advance(calendar, 180);
assert(calendar.harness.persist(calendar.clock.now));
assert.equal(calendar.sandbox.SaveSystem.load(calendar.sandbox.Platform, calendar.clock.now)
  .snapshot.systems.world.calendar.year, 342);

const battle = createHarness();
assert(battle.api.commands.startAction({ key: 'combat:region:qingyunOutskirts:thornHare' }).ok);
const loss = advance(battle, 120);
assert.equal(loss.action.stopReason, 'defeated');
assert.equal(loss.combat.retreatReason, 'team_defeated');
console.log('Player rewards, lifespan, adulthood, calendar rollover and party defeat passed.');
