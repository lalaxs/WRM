'use strict';
const assert = require('assert');
const Content = require('../content/lineages');
const Lineages = require('../core/lineages');
const { createRuntime } = require('./dom-harness');
const now = 1735689600000;
const runtime = createRuntime({}, now, null, true, { requestTestHarness: true });
const { api, sandbox, store } = runtime;
const h = sandbox.__GameTestHarness;
const clone = x => JSON.parse(JSON.stringify(x));
assert.deepStrictEqual(Content.SPECIES.map(x => x.id), ['human','fox','merfolk','dragon','flora']);
assert.strictEqual(Content.SPECIES.reduce((sum,x) => sum+x.weight,0),100);
const generated = new Set(Array.from({length:2000},(_,i) => Lineages.born('birth:'+i)));
assert.strictEqual(generated.size,5);
assert.strictEqual(Lineages.monthlyAction({status:'living',realmStage:1,identity:{speciesId:'fox'}},1,.01),
  'lineage_corruption','a first corruption is eligible without a twelve-month recovery cooldown');
const hostile = Object.defineProperty({}, 'active', { get() { throw Error('getter invoked'); } });
assert.strictEqual(Lineages.normalizeDemonic(hostile).active,false);
assert(api.commands.confirmCreate().ok);
let model = clone(h.__test.snapshotModel()); model.player.lingshi = 1000;
h.__test.replaceModel(model);
const visitors = {};
for (const row of Content.SPECIES) {
  const result = api.commands.seekLineage({speciesId:row.id});
  assert(result.ok, result.message);
  visitors[row.id] = result.data.npcId;
  const detail = api.queries.relationship({npcId:result.data.npcId});
  assert.strictEqual(detail.lineage.speciesId,row.id);
  assert.strictEqual(detail.lineage.demonic,false);
  const beforeRepeat = h.__test.snapshotModel().player.lingshi;
  assert.strictEqual(api.commands.seekLineage({speciesId:row.id}).code,'visit_cooldown');
  assert.strictEqual(h.__test.snapshotModel().player.lingshi,beforeRepeat);
}
assert.strictEqual(h.__test.snapshotModel().player.lingshi,950);
const found = api.commands.seekLineage({speciesId:'corrupted'});
assert(found.ok);
const id = found.data.npcId;
const detail = api.queries.relationship({npcId:id});
assert(detail.lineage.demonic);
assert(api.queries.social({npcId:id}).interactions.some(x => x.id==='purifyHeart'));
const reopened = createRuntime(store,now,null,false);
assert(reopened.api.queries.relationship({npcId:id}).lineage.demonic,
  'the encountered corruption persists through the production save normalizers');
model = clone(h.__test.snapshotModel());
const faceBefore = clone(model.systems.npcs.records[id].identity);
const completed = sandbox.Social.complete(model,'social:'+id+':purifyHeart',
  { random:()=>.5, nowSeconds:()=>120 }, null);
assert(completed.ok,completed.code);
assert.strictEqual(completed.state.systems.npcs.records[id].demonic.active,false);
assert.deepStrictEqual(clone(completed.state.systems.npcs.records[id].identity),faceBefore,
  'purification restores only state, preserving species and base portrait identity');
assert.strictEqual(completed.state.systems.npcs.records[id].demonic.recoveries,1);
assert(!sandbox.Social.complete(completed.state,'social:'+id+':purifyHeart',
  {random:()=>.5},null).ok,'a completed purification cannot award twice');
const foxId = visitors.fox;
assert(sandbox.Social.query(model,foxId).interactions.some(x => x.id==='foxIllusion'));
assert(!sandbox.Social.query(model,foxId).interactions.some(x => x.id==='dragonWaters'));
model.systems.world.calendar.year=3;
sandbox.PersonGraph.resetDaily(model);
const pick={kind:'lineage',aId:foxId,bId:null,known:true,regionId:model.player.regionId,action:'lineage_corruption'};
const monthEvents = model.systems.world.calendar.monthEventsCreated;
assert(sandbox.WorldEventGen.doevent(model,pick,()=>.5));
assert(model.systems.npcs.records[foxId].demonic.active);
assert.strictEqual(model.systems.world.calendar.monthEventsCreated,monthEvents+1);
assert.strictEqual(sandbox.WorldEventGen.doevent(model,pick,()=>.5),null);
assert.strictEqual(model.systems.world.calendar.monthEventsCreated,monthEvents+1);
const normalized = sandbox.Stage4State.normalize(model);
assert.strictEqual(normalized.systems.npcs.records[foxId].identity.speciesId,'fox');
assert.strictEqual(normalized.systems.npcs.records[foxId].demonic.active,true);
const legacy = clone(model); delete legacy.systems.npcs.records[foxId].identity.speciesId;
delete legacy.systems.npcs.records[foxId].demonic;
const clean = sandbox.Stage4State.normalize(legacy).systems.npcs.records[foxId];
assert.strictEqual(clean.identity.speciesId,'human'); assert.strictEqual(clean.demonic.active,false);
console.log('Lineages: five births/encounters, per-month costs, species interactions, corruption, purification, save/reload and legacy defaults passed.');
