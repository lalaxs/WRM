'use strict';

const assert = require('assert');
const { createRuntime, byClass, firstClass } = require('./dom-harness');
const NIE = require('../nie-manifest');
const store = {};
const { api, ui, root, sandbox } = createRuntime(store, 1735689600000, null, true,
  { requestTestHarness: true });
const clone = value => JSON.parse(JSON.stringify(value));
const model = () => sandbox.__GameTestHarness.__test.snapshotModel();

ui.renderGame(true);
assert.strictEqual(firstClass(root, 'creator-genders').style.display, 'none');
assert.strictEqual(api.commands.setAppearancePreviewGender({ gender: 'b' }).code, 'invalid_state');
assert(api.commands.confirmCreate().ok);
ui.renderGame(true);
const editIndex = api.queries.navigation().items.findIndex(item => item.label === '设置');
api.commands.switchNav({ index: editIndex });
ui.renderGame(true);
const [female, male] = byClass(root, 'creator-gender');
assert.strictEqual(firstClass(root, 'creator-genders').style.display, 'flex');
assert.strictEqual(female.getAttribute('aria-pressed'), 'true');

api.commands.stepAppearance({ part: 'cloth', delta: 1 });
const femaleDraft = clone(api.queries.app().appearance.indices);
const beforePreview = clone(model());
const savedBeforePreview = store.cloud_save_v1;
male.click();
assert.strictEqual(male.getAttribute('aria-pressed'), 'true');
assert.strictEqual(api.queries.app().appearance.gender, 'b');
for (const part of Object.keys(femaleDraft)) {
  assert.strictEqual(api.queries.app().appearance.counts[part], NIE.b[part].length);
}
const beforeCloth = api.queries.app().appearance.indices.cloth;
const clothRow = byClass(root, 'sel-row').find(row => row.getAttribute('data-part') === 'cloth');
byClass(clothRow, 'sel-arrow')[1].click();
assert.strictEqual(api.queries.app().appearance.indices.cloth, (beforeCloth + 1) % NIE.b.cloth.length,
  'the existing arrow controls edit the selected male preview');
const style = NIE.b.hairSets[0];
function select(part, index) {
  api.commands.stepAppearance({ part, delta: index - api.queries.app().appearance.indices[part] });
}
select('hair_qian', style.qian);
select('hair_hou', style.hou);
select('cloth', style.cloth);
const maleDraft = clone(api.queries.app().appearance.indices);
assert.strictEqual(maleDraft.cloth, style.cloth);
female.click();
assert.deepStrictEqual(clone(api.queries.app().appearance.indices), femaleDraft);
male.click();
assert.deepStrictEqual(clone(api.queries.app().appearance.indices), maleDraft);
api.commands.randomizeAppearance();
assert.deepStrictEqual(clone(model()), beforePreview,
  'male preview edits/randomization must not alter the player model or gameplay RNG');
assert.strictEqual(store.cloud_save_v1, savedBeforePreview,
  'preview never writes a save');
assert.strictEqual(firstClass(root, 'btn-confirm').textContent, '返回游戏');
firstClass(root, 'btn-confirm').click();
assert.strictEqual(api.queries.app().phase, 'game');
assert.deepStrictEqual(JSON.parse(store.cloud_save_v1).appearance.parts, femaleDraft,
  'returning from male preview saves the female draft, never male indices');
assert.strictEqual(api.queries.app().appearance.gender, 'g');
api.commands.switchNav({ index: editIndex });
ui.renderGame(true);
assert.strictEqual(api.queries.app().appearance.gender, 'g');
assert.strictEqual(firstClass(root, 'btn-confirm').textContent, '保存并返回');
const reopened = createRuntime(store, 1735689600000, null, false);
assert.strictEqual(reopened.api.queries.app().appearance.gender, 'g');
assert.deepStrictEqual(clone(reopened.api.queries.app().appearance.indices), femaleDraft);
assert.strictEqual(api.commands.setAppearancePreviewGender({ gender: 'invalid' }).code, 'invalid_argument');
console.log('Male editor preview: independent drafts, male catalog, randomization and player save isolation passed.');
