(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else if (root) root.GameAppearance = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  // Owns portrait composition and bitmap caches.
  // All game-specific dependencies are supplied by the composition root.
  function create(deps) {
    function migrateLegacyParts(raw) {
      const source = raw && typeof raw === 'object' && !Array.isArray(raw)
        ? Object.assign({}, raw)
        : {};
      if (Object.prototype.hasOwnProperty.call(source, 'hair') &&
          !Object.prototype.hasOwnProperty.call(source, 'hair_hou')) {
        source.hair_hou = source.hair;
        source.hair_qian = source.hair;
      }
      delete source.eyebrush;
      delete source.hair;
      return source;
    }

    function normalizeParts(raw, gender) {
      const g = gender === 'b' ? 'b' : 'g';
      const source = migrateLegacyParts(raw);
      const catalog = deps.NIE && deps.NIE[g] ? deps.NIE[g] : null;
      const normalized = {};
      for (const cat of deps.CATS) {
        const list = catalog && Array.isArray(catalog[cat]) ? catalog[cat] : [];
        const numeric = Number(source[cat]);
        const index = Number.isFinite(numeric) ? Math.floor(numeric) : 0;
        normalized[cat] = list.length > 0
          ? (index >= 0 && index < list.length ? index : 0)
          : 0;
      }
      if (deps.HairRules && typeof deps.HairRules.normalizeHairParts === 'function') {
        return deps.HairRules.normalizeHairParts(g, normalized);
      }
      return normalized;
    }

    function appearanceIndices(appearance) {
      const current = appearance || deps.state;
      const indices = normalizeParts(current.parts, current.gender);
      if (deps.HairRules && typeof deps.HairRules.styleIndex === 'function') {
        indices.hair_style = deps.HairRules.styleIndex(current.gender, indices);
      }
      return indices;
    }

    function appearanceCounts(appearance) {
      const current = appearance || deps.state;
      const gender = current.gender === 'b' ? 'b' : 'g';
      const catalog = deps.NIE && deps.NIE[gender] ? deps.NIE[gender] : null;
      const counts = {};
      for (let index = 0; index < deps.CATS.length; index++) {
        const cat = deps.CATS[index];
        const list = catalog && Array.isArray(catalog[cat]) ? catalog[cat] : [];
        counts[cat] = list.length;
      }
      return counts;
    }

    // Charge pending loads at their decoded RGBA size, including expanded hair.
    // A hit moves to the end so frequently shared layers survive scrolling.
    function pixelCache(mib, dispose) {
      const limit = mib * 1024 * 1024 / 4;
      const entries = new Map();
      let pixels = 0;
      function trim(budget) {
        while (pixels > budget) {
          const key = entries.keys().next().value;
          const entry = entries.get(key);
          entries.delete(key);
          pixels -= entry.pixels;
          dispose(entry.value);
        }
      }
      return {
        get(key) {
          const entry = entries.get(key);
          if (!entry) return null;
          entries.delete(key);
          entries.set(key, entry);
          return entry.value;
        },
        add(key, value, cost) {
          entries.set(key, { value, pixels: cost });
          pixels += cost;
          trim(limit);
        },
        clear() { trim(0); }
      };
    }

    function releaseCanvas(canvas) {
      if (canvas) { canvas.width = 0; canvas.height = 0; }
    }

    const layers = pixelCache(24, function (bitmap) {
      if (bitmap.getContext) return releaseCanvas(bitmap);
      bitmap.onload = bitmap.onerror = null;
      if (bitmap.removeAttribute) bitmap.removeAttribute('src');
    });
    const portraits = pixelCache(10, releaseCanvas);
    let partialScratch = null;

    function ready(img) {
      return img && (img.sheet || img._ready || (img.complete && img.naturalWidth !== 0));
    }

    function requestLayer(key, src, pixels, onReady) {
      const img = deps.Platform.createImage();
      img.decoding = 'async';
      img.onload = function () {
        img._ready = true;
        if (onReady) onReady();
        const ui = deps.XiuxianUi;
        if (ui && ui.wakePendingPortraits) ui.wakePendingPortraits();
      };
      img.onerror = function () {
        img._failed = true;
        console.warn('[立绘] 加载失败:', src);
        const ui = deps.XiuxianUi;
        if (ui && ui.wakePendingPortraits) ui.wakePendingPortraits();
      };
      layers.add(key, img, pixels);
      img.src = src;
      return img;
    }

    function thumbnail(gender, key) {
      const sheet = deps.thumbnails[gender];
      const frame = sheet.frames[key];
      if (!frame) return undefined;
      const cacheKey = 'sheet/' + gender;
      const bitmap = layers.get(cacheKey) || requestLayer(cacheKey, deps.ASSET_BASE + sheet.file,
        sheet.size[0] * sheet.size[1]);
      if (bitmap && bitmap._failed) return undefined;
      return ready(bitmap) ? { sheet: bitmap, frame } : null;
    }

    function drawSprite(context, sprite, x, y, width, height) {
      if (!sprite.sheet) {
        context.drawImage(sprite, x, y, width, height);
        return;
      }
      const [sx, sy, sw, sh, left, top, w, h] = sprite.frame;
      context.drawImage(sprite.sheet, sx, sy, sw, sh,
        x + left * width / w, y + top * height / h, sw * width / w, sh * height / h);
    }

    function lineageAssets(appearance) {
      const id = appearance.speciesId;
      // Compact fox-ear roots tuck beneath the existing foreground hair.
      const assets = id === 'fox' ? [{ key: 'fox', stage: 'face' }]
        : id === 'merfolk' ? [{ key: 'merfolk', stage: 'face' }]
        : id === 'dragon' ? [{ key: 'dragon-face', stage: 'face' }, { key: 'dragon-head', stage: 'head' }]
        : id === 'flora' ? [{ key: appearance.demonic ? 'flora-face-demonic' : 'flora-face', stage: 'face' },
          { key: 'flora-head', stage: 'head' }] : [];
      if (appearance.demonic) assets.push(
        { key: 'demonic-back', stage: 'back' }, { key: 'demonic-front', stage: 'face' });
      return assets;
    }

    function loadLineage(gender, key) {
      const id = gender + '/' + key;
      const cached = layers.get(id);
      if (cached) return cached;
      return requestLayer(id, deps.ASSET_BASE + 'NIE/lineages/' + id + '.png', 360 * 360);
    }

    function demonicEyes(img, gender, index) {
      const key = (img.sheet ? 'small-red/' : 'red/') + gender + '/' + index;
      const cached = layers.get(key);
      if (cached) return cached;
      const w = img.sheet ? img.frame[6] : img.naturalWidth || img.width || 360;
      const h = img.sheet ? img.frame[7] : img.naturalHeight || img.height || 360;
      const color = deps.Platform.createCanvas(); color.width = w; color.height = h;
      const cc = color.getContext('2d'); drawSprite(cc, img, 0, 0, w, h);
      cc.globalCompositeOperation = 'source-in'; cc.fillStyle = '#842936'; cc.fillRect(0, 0, w, h);
      const result = deps.Platform.createCanvas(); result.width = w; result.height = h;
      const rc = result.getContext('2d'); drawSprite(rc, img, 0, 0, w, h);
      // Color blending preserves the original eye's luminance, pupil, whites,
      // highlights and geometry. It never edits the original sprite file.
      rc.globalCompositeOperation = 'color'; rc.drawImage(color, 0, 0);
      releaseCanvas(color);
      layers.add(key, result, w * h);
      return result;
    }

    function nieAssetFolder(g) {
      return g === 'b' ? 'boy' : 'girl';
    }

    function assetRel(g, c, i) {
      const catalog = deps.NIE && deps.NIE[g] ? deps.NIE[g] : null;
      const list = catalog && Array.isArray(catalog[c]) ? catalog[c] : [];
      if (!list.length) return null;
      const name = list[i] || list[0];
      if (!name) return null;
      const frame = catalog.layerFrames && catalog.layerFrames[name];
      return 'NIE/' + nieAssetFolder(g) + '/' + (frame ? frame.file : name);
    }

    function portraitLayout(appearance) {
      const current = appearance || deps.state || {};
      const gender = current.gender === 'b' ? 'b' : 'g';
      const parts = current.parts || {};
      const catalog = deps.NIE && deps.NIE[gender];
      const frames = catalog && catalog.layerFrames;
      const expanded = !!frames && ['hair_hou', 'hair_qian'].some(function (cat) {
        const list = catalog[cat] || [];
        return !!frames[list[parts[cat] || 0]];
      });
      return expanded
        ? { width: 540, height: 450, originX: 90, originY: 90, expanded: true }
        : { width: 360, height: 360, originX: 0, originY: 0, expanded: false };
    }

    function drawLayer(context, img, gender, category, index, layout) {
      const catalog = deps.NIE[gender];
      const filename = catalog[category][index] || catalog[category][0];
      const frame = catalog.layerFrames && catalog.layerFrames[filename];
      const scale = 300 / 360;
      const origin = frame ? frame.origin : [0, 0];
      const size = frame ? frame.size : [360, 360];
      drawSprite(context, img,
        (layout.originX - origin[0]) * scale,
        (layout.originY - origin[1]) * scale,
        size[0] * scale, size[1] * scale);
    }

    function assetPath(g, c, i) {
      const rel = assetRel(g, c, i);
      if (!rel) return '';
      const segments = rel.split('/');
      const fileName = segments.pop();
      return deps.ASSET_BASE + segments.join('/') + '/' + deps.encodeURIComponent(fileName);
    }

    function loadImg(g, c, i) {
      const key = g + '/' + c + '/' + i;
      const cached = layers.get(key);
      if (cached) return cached;
      const src = assetPath(g, c, i);
      if (!src) return null;
      const catalog = deps.NIE[g];
      const frame = catalog.layerFrames && catalog.layerFrames[catalog[c][i] || catalog[c][0]];
      return requestLayer(key, src, frame ? frame.size[0] * frame.size[1] : 360 * 360, function () {
        // 仅当加载的是玩家当前装备部件时才脏化玩家合成；
        // NPC 立绘共用 loadImg，否则会在批量加载时每帧触发全量合成卡顿。
        if (deps.state.gender === g &&
            deps.state.parts &&
            Number(deps.state.parts[c]) === Number(i)) {
          deps.state.dirty = true;
          try {
            if (typeof deps.XiuxianUi !== 'undefined' &&
                deps.XiuxianUi &&
                deps.XiuxianUi.shell) {
              deps.XiuxianUi.shell._avatarDirty = true;
            }
          } catch (error) { /* ignore */ }
        }
      });
    }

    let off = null, offCtx = null;

    function ensureOff() {
      if (offCtx) return;
      off = deps.Platform.createCanvas();  // 离屏画布（合成用，不挂 DOM）
      off.width = 300; off.height = 300;
      offCtx = off.getContext('2d');
    }

    function composite() {
      ensureOff();
      const layout = portraitLayout();
      sizeComposite(off, layout);
      off._nieLayout = layout;
      offCtx.clearRect(0, 0, off.width, off.height);
      for (const c of deps.CATS) {
        const list = deps.NIE[deps.state.gender][c];
        if (!Array.isArray(list) || list.length === 0) continue;
        const i = deps.state.parts[c];
        const img = loadImg(deps.state.gender, c, i);
        if (ready(img)) {
          drawLayer(offCtx, img, deps.state.gender, c, i, layout);
        }
      }
      deps.state.cache = off;            // 缓存整张合成结果
      deps.state.dirty = false;
    }

    function getCharCache() { if (deps.state.dirty) composite(); return deps.state.cache; }

    function hashSeed(text) {
      const source = String(text || '');
      let hash = 2166136261;
      for (let index = 0; index < source.length; index++) {
        hash ^= source.charCodeAt(index);
        hash = Math.imul(hash, 16777619);
      }
      return hash >>> 0;
    }

    function nieGenderForPerson(genderId) {
      return genderId === 'male' ? 'b' : 'g';
    }

    function randomNieParts(seedText, genderId) {
      const gender = nieGenderForPerson(genderId);
      const catalog = deps.NIE && deps.NIE[gender] ? deps.NIE[gender] : null;
      const parts = {};
      let cursor = hashSeed(seedText + ':' + gender);
      deps.CATS.forEach(function (cat) {
        if (cat === 'hair_hou' || cat === 'hair_qian') return;
        const list = catalog && Array.isArray(catalog[cat]) ? catalog[cat] : [];
        const count = Math.max(1, list.length || 1);
        cursor = (Math.imul(cursor, 1664525) + 1013904223) >>> 0;
        parts[cat] = cursor % count;
      });
      parts.hair_hou = 0;
      parts.hair_qian = 0;
      if (deps.HairRules && typeof deps.HairRules.randomHairParts === 'function') {
        cursor = (Math.imul(cursor, 1664525) + 1013904223) >>> 0;
        // Reuse player hair rules after the other rolls to preserve NPC features.
        const styled = deps.HairRules.randomHairParts(
          gender,
          parts,
          catalog && Array.isArray(catalog.hair_hou) ? catalog.hair_hou.length : 0,
          catalog && Array.isArray(catalog.hair_qian) ? catalog.hair_qian.length : 0,
          cursor
        );
        parts.hair_hou = styled.hair_hou;
        parts.hair_qian = styled.hair_qian;
        if (Number.isInteger(styled.deco)) parts.deco = styled.deco;
      }
      return { gender: gender, parts: parts };
    }

    function sizeComposite(canvas, layout, scale = 1) {
      const w = layout.width * 300 / 360 * scale, h = layout.height * 300 / 360 * scale;
      if (canvas.width !== w) canvas.width = w;
      if (canvas.height !== h) canvas.height = h;
    }

    function niePortraitCacheKey(appearance) {
      if (!appearance || !appearance.parts) return '';
      const gender = appearance.gender === 'b' ? 'b' : 'g';
      const parts = appearance.parts;
      let key = gender;
      for (let index = 0; index < deps.CATS.length; index++) {
        const cat = deps.CATS[index];
        key += ':' + (Number.isFinite(parts[cat]) ? parts[cat] : 0);
      }
      key += ':' + (appearance.speciesId || 'human') + ':' + (appearance.demonic ? 1 : 0);
      return key;
    }

    function releaseCaches() {
      layers.clear();
      portraits.clear();
      releaseCanvas(partialScratch);
      releaseCanvas(off);
      partialScratch = off = offCtx = deps.state.cache = null;
      deps.state.dirty = true;
    }

    function drawCharacterAppearance(targetCanvas, appearance, options) {
      if (!targetCanvas || typeof targetCanvas.getContext !== 'function') {
        return false;
      }
      if (!appearance || !appearance.parts) return false;
      const gender = appearance.gender === 'b' ? 'b' : 'g';
      const parts = appearance.parts;
      const small = deps.thumbnails && options && options.cssWidth > 0 && options.cssWidth <= 80 &&
        options.cssHeight > 0 && options.cssHeight <= 80 && !options.fullPortrait && !options.verticalPortrait;
      const cacheKey = (small ? 'small/' : 'full/') + niePortraitCacheKey(appearance);
      let scratch = portraits.get(cacheKey);
      let complete = !!scratch;
      if (!scratch) {
        const layout = portraitLayout(appearance);
        if (!partialScratch) partialScratch = deps.Platform.createCanvas();
        scratch = partialScratch;
        const rasterScale = small ? 0.6 : 1;
        sizeComposite(scratch, layout, rasterScale);
        scratch._nieLayout = layout;
        scratch._rasterScale = rasterScale;
        const scratchCtx = scratch.getContext('2d');
        if (!scratchCtx) return false;
        scratchCtx.setTransform(rasterScale, 0, 0, rasterScale, 0, 0);
        scratchCtx.clearRect(0, 0, scratch.width / rasterScale, scratch.height / rasterScale);
        let painted = 0;
        let expected = 0;
        const extras = lineageAssets(appearance);
        expected += extras.length;
        function paintExtras(stage) {
          extras.forEach(function (extra) {
            if (extra.stage !== stage) return;
            let img = small ? thumbnail(gender, 'lineage/' + extra.key) : undefined;
            if (img === undefined) img = loadLineage(gender, extra.key);
            if (!ready(img)) return;
            drawSprite(scratchCtx, img, layout.originX * 300 / 360,
              layout.originY * 300 / 360, 300, 300);
            painted++;
          });
        }
        paintExtras('back');
        for (let index = 0; index < deps.CATS.length; index++) {
          const cat = deps.CATS[index];
          if (cat === 'hair_qian') paintExtras('face');
          if (cat === 'deco') paintExtras('head');
          const list = deps.NIE[gender] && deps.NIE[gender][cat];
          if (!Array.isArray(list) || list.length === 0) continue;
          expected++;
          const partIndex = Number.isFinite(parts[cat]) ? parts[cat] : 0;
          let img = small ? thumbnail(gender, cat + '/' + partIndex) : undefined;
          if (img === undefined) img = loadImg(gender, cat, partIndex);
          if (ready(img)) {
            drawLayer(scratchCtx, cat === 'eyes' && appearance.demonic ? demonicEyes(img, gender, partIndex) : img,
              gender, cat, partIndex, layout);
            painted++;
          }
        }
        if (!painted) return false;
        complete = painted === expected;
        if (complete) {
          portraits.add(cacheKey, scratch, scratch.width * scratch.height);
          partialScratch = null;
        }
      }
      if (!paintPortrait(targetCanvas, scratch, options)) return false;
      return complete ? true : 'partial';
    }

    function paintPortrait(targetCanvas, source, options) {
      const target = targetCanvas.getContext('2d');
      if (!target) return false;
      const targetDpr = typeof window !== 'undefined' &&
        Number.isFinite(Number(window.devicePixelRatio))
        // 高 DPR 手机上 3x 立绘绘制成本过高；2x 观感足够。
        ? Math.max(1, Math.min(2, Number(window.devicePixelRatio)))
        : 1;
      const hintedWidth = options && Number(options.cssWidth);
      const hintedHeight = options && Number(options.cssHeight);
      const cssWidth = Math.max(
        1,
        (Number.isFinite(hintedWidth) && hintedWidth > 0
          ? hintedWidth
          : 0) ||
          Number(targetCanvas.clientWidth) ||
          Number(targetCanvas.width) / targetDpr ||
          1
      );
      const cssHeight = Math.max(
        1,
        (Number.isFinite(hintedHeight) && hintedHeight > 0
          ? hintedHeight
          : 0) ||
          Number(targetCanvas.clientHeight) ||
          Number(targetCanvas.height) / targetDpr ||
          1
      );
      const physicalWidth = Math.max(1, Math.round(cssWidth * targetDpr));
      const physicalHeight = Math.max(1, Math.round(cssHeight * targetDpr));
      if (targetCanvas.width !== physicalWidth) targetCanvas.width = physicalWidth;
      if (targetCanvas.height !== physicalHeight) {
        targetCanvas.height = physicalHeight;
      }
      if (typeof target.setTransform === 'function') {
        target.setTransform(targetDpr, 0, 0, targetDpr, 0, 0);
      }
      if (typeof target.clearRect === 'function') {
        target.clearRect(0, 0, cssWidth, cssHeight);
      }
      const layout = source._nieLayout;
      const expanded = layout && layout.expanded;
      let sx = expanded ? layout.originX * 300 / 360 : 0;
      let sy = expanded ? layout.originY * 300 / 360 : 0;
      let sw = 300;
      let sh = 300;
      if (expanded && options && options.fullPortrait) {
        sx = 0; sy = 0; sw = source.width; sh = source.height;
      } else if (expanded && options && options.verticalPortrait) {
        sy = 0; sh = source.height;
      }
      const rasterScale = source._rasterScale || 1;
      const scale = Math.min(cssWidth / sw, cssHeight / sh);
      target.drawImage(
        source, sx * rasterScale, sy * rasterScale, sw * rasterScale, sh * rasterScale,
        (cssWidth - sw * scale) / 2,
        (cssHeight - sh * scale) / 2,
        sw * scale, sh * scale
      );
      return true;
    }

    function drawCharacter(targetCanvas, options) {
      if (!targetCanvas || typeof targetCanvas.getContext !== 'function') {
        return false;
      }
      const source = getCharCache();
      if (!source) return false;
      return paintPortrait(targetCanvas, source, options);
    }

    return Object.freeze({ normalizeParts, appearanceIndices, appearanceCounts, composite, randomNieParts, portraitLayout, drawCharacterAppearance, drawCharacter, releaseCaches });
  }

  return Object.freeze({ create: create });
});
