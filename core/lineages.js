(function (root, factory) {
  'use strict';
  const api = typeof module === 'object' && module.exports
    ? factory(require('../content/lineages.js')) : factory(root.LineageContent);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.Lineages = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (Content) {
  'use strict';
  function data(raw, key) {
    if (!raw || typeof raw !== 'object') return undefined;
    const d = Object.getOwnPropertyDescriptor(raw, key);
    return d && Object.prototype.hasOwnProperty.call(d, 'value') ? d.value : undefined;
  }
  function hash(text) {
    let value = 2166136261;
    for (const c of String(text)) value = Math.imul(value ^ c.charCodeAt(0), 16777619);
    return value >>> 0;
  }
  function speciesId(id) { return Content.get(id).id; }
  function born(seed) {
    let roll = hash('lineage:' + seed) % 100;
    for (const row of Content.SPECIES) { roll -= row.weight; if (roll < 0) return row.id; }
    return 'human';
  }
  function text(value) { return typeof value === 'string' ? value.slice(0, 160) : ''; }
  function number(value) { return Number.isFinite(value) ? Math.max(0, Math.floor(value)) : 0; }
  function normalizeDemonic(raw) {
    return { active: data(raw, 'active') === true,
      changedMonth: number(data(raw, 'changedMonth')),
      cause: text(data(raw, 'cause')), eventId: text(data(raw, 'eventId')),
      recoveries: Math.min(100000, number(data(raw, 'recoveries'))) };
  }
  function view(person) {
    const row = Content.get(person && person.identity && person.identity.speciesId);
    const status = normalizeDemonic(person && person.demonic);
    return { speciesId: row.id, speciesName: row.name, speciesSummary: row.summary,
      demonic: status.active, stateLabel: status.active ? '入魔' : '',
      stateSummary: status.active ? (status.cause || '魔气侵扰，道心失守；可协助清心化魔。') : '',
      recoveries: status.recoveries };
  }
  function change(person, active, month, cause, eventId) {
    if (!person || person.status !== 'living' || typeof active !== 'boolean') return false;
    const previous = normalizeDemonic(person.demonic);
    if (previous.active === active || (eventId && previous.eventId === eventId)) return false;
    person.demonic = { active: active === true, changedMonth: number(month),
      cause: text(cause), eventId: text(eventId), recoveries: previous.recoveries + (active ? 0 : 1) };
    return true;
  }
  function monthlyAction(person, month, roll) {
    if (!person || person.status !== 'living' || person.lifeStage === 'child') return null;
    const state = normalizeDemonic(person.demonic);
    const cooled = !state.eventId || month - state.changedMonth >= 12;
    if (!state.active && cooled && person.realmStage >= 1 && roll < 0.045) return 'lineage_corruption';
    if (view(person).speciesId !== 'human' && roll >= 0.045 && roll < 0.20) return 'lineage_lore';
    return null;
  }
  function narrative(person, action) {
    const name = '【' + person.identity.name + '】';
    return action === 'lineage_corruption'
      ? name + '修行时急于求进，运气失衡，心魔乘隙而入。再见时眼神已变，鬓侧隐现魔纹，尚能认出昔日故人。'
      : name + Content.get(view(person).speciesId).lore;
  }
  return Object.freeze({ hash, speciesId, born, normalizeDemonic, view, change, monthlyAction, narrative });
});
