(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PlayerCultivation = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function ownValue(record, key) {
    if (!record || typeof record !== 'object') return undefined;
    const descriptor = Object.getOwnPropertyDescriptor(record, key);
    return descriptor && descriptor.value;
  }

  // Standalone Stage 2 rules also accept players without a breakthrough record.
  function read(player, legacyKey = 'xiwei') {
    const progress = ownValue(player, 'breakthrough');
    return progress ? ownValue(progress, 'cultivation') : ownValue(player, legacyKey);
  }

  function write(player, value, legacyKey = 'xiwei') {
    const progress = ownValue(player, 'breakthrough');
    if (progress) {
      progress.cultivation = value;
      if (Object.hasOwn(player, 'xiwei')) player.xiwei = value;
    } else {
      player[legacyKey] = value;
    }
  }

  return Object.freeze({ read, write });
});
