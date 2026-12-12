(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LineageContent = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const SPECIES = Object.freeze([
    { id: 'human', name: '人族', weight: 62, summary: '凡人修士，以道心与功行求索长生。', lore: '与你谈起早年求师问道的经历，言及修行艰难，仍不改向道之心。' },
    { id: 'fox', name: '狐族', weight: 12, summary: '山野狐属修炼化形，常以幻术护身。', lore: '与你夜话山中旧事，撤去幻术后露出狐耳，笑说旧日恩情从未忘记。' },
    { id: 'merfolk', name: '鲛人', weight: 10, summary: '水居鲛人，善织鲛绡，泣泪成珠。', lore: '取出一幅亲织鲛绡，与你讲起海中故乡；细鳞在灯下泛起淡光。' },
    { id: 'dragon', name: '龙族', weight: 6, summary: '龙属化形，亲近水脉，修行常与天劫相随。', lore: '与你同观水势，讲起水府旧事与渡劫艰险，鬓侧龙鳞一闪而隐。' },
    { id: 'flora', name: '草木精', weight: 10, summary: '花草树木得灵化形，亲近生机，知四时枯荣。', lore: '与你照看一株新芽，说起本体初得灵识时的光景，眉间花叶悄然舒展。' }
  ].map(Object.freeze));
  function get(id) { return SPECIES.find(function (row) { return row.id === id; }) || SPECIES[0]; }
  return Object.freeze({ SPECIES, get, VISIT_COST: 10, PURIFY_SECONDS: 120,
    SOURCES: Object.freeze([
      'https://www.shidianguji.com/zh/book/HY0002/chapter/1lp4dx5tyu61f',
      'https://www.shidianguji.com/zh/book/XYXLZZY/chapter/1l6393v1l3gn4',
      'https://zh.wikisource.org/zh-hans/蜀山劍俠傳/186'
    ]) });
});
