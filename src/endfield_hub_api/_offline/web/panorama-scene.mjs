// The wide Panorama scene is used by the builder, showcase, and PNG export.
import {
  box, cells, contain, cover, drawSquad, end, fit, glyph, gradient, gridHeight,
  layoutSquad, line, noteLines, rect,
} from './card-scene.mjs?v=2';
import {panoramaIcon as gameIcon} from './panorama-model.mjs?v=5';
import {mountPanoramaMotion} from './panorama-motion.mjs?v=4';
export {panoramaModel} from './panorama-model.mjs?v=5';

const WHITE = '#f7faf8', SOFT = '#e0e7e7', MUTED = '#bac5c7', RULE = '#dce6e935';
const artColors = new WeakMap(), softPortraits = new WeakMap();
let grain;

function round(ctx, b, radius) {
  const {x, y, w, h} = b, r = Math.min(radius, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function panel(ctx, b, fill, radius = 5) {
  round(ctx, b, radius);
  ctx.fillStyle = fill;
  ctx.fill();
}

function circle(ctx, x, y, radius, fill, stroke, width = 1) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.lineWidth = width; ctx.strokeStyle = stroke; ctx.stroke(); ctx.lineWidth = 1; }
}

function wash(ctx, b, stops, horizontal = false) {
  rect(ctx, b.x, b.y, b.w, b.h, gradient(ctx, b.x, b.y,
    horizontal ? b.x + b.w : b.x, horizontal ? b.y : end(b), stops));
}

function texture(ctx, w, h) {
  if (!grain) {
    grain = document.createElement('canvas');
    grain.width = grain.height = 104;
    const g = grain.getContext('2d');
    if (!g) return;
    const pixels = g.createImageData(grain.width, grain.height);
    let seed = 6271;
    for (let i = 0; i < pixels.data.length; i += 4) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      pixels.data[i] = pixels.data[i + 1] = pixels.data[i + 2] = seed >>> 31 ? 255 : 0;
      pixels.data[i + 3] = seed >>> 26;
    }
    g.putImageData(pixels, 0, 0);
  }
  const pattern = ctx.createPattern(grain, 'repeat');
  if (pattern) {
    ctx.globalAlpha = .54;
    rect(ctx, 0, 0, w, h, pattern);
    ctx.globalAlpha = 1;
  }
}

function colors(image) {
  if (!image) return [63, 91, 103];
  if (artColors.has(image)) return artColors.get(image);
  const p = document.createElement('canvas');
  p.width = p.height = 40;
  const ctx = p.getContext('2d', {willReadFrequently: true});
  let chosen = [63, 91, 103];
  if (ctx) try {
    ctx.drawImage(image, 0, 0, p.width, p.height);
    const pixels = ctx.getImageData(0, 0, p.width, p.height).data, bins = new Map();
    for (let i = 0; i < pixels.length; i += 4) {
      const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
      const chroma = Math.max(r, g, b) - Math.min(r, g, b);
      const light = (r + g + b) / 3;
      if (pixels[i + 3] < 160 || chroma < 25 || light < 38 || light > 215) continue;
      const key = [r >> 6, g >> 6, b >> 6].join(':');
      const bin = bins.get(key) || [0, 0, 0, 0];
      const weight = .65 + chroma / 92;
      bin[0] += weight; bin[1] += r * weight; bin[2] += g * weight; bin[3] += b * weight;
      bins.set(key, bin);
    }
    const best = [...bins.values()].sort((a, b) => b[0] - a[0])[0];
    if (best) chosen = best.slice(1).map(v => Math.round(v / best[0]));
  } catch { /* The card still has a complete backdrop if sampling is unavailable. */ }
  artColors.set(image, chosen);
  return chosen;
}

// A network failure must not turn the central illustration into a banner crop.
function softenedPortrait(image) {
  if (!image) return null;
  if (softPortraits.has(image)) return softPortraits.get(image);
  const surface = document.createElement('canvas');
  surface.width = 850; surface.height = 760;
  const c = surface.getContext('2d');
  if (!c) return null;
  cover(c, image, box(0, 0, surface.width, surface.height), .59, .2);
  c.globalCompositeOperation = 'destination-in';
  wash(c, box(0, 0, surface.width, surface.height),
    [[0, '#0000'], [.17, '#000'], [.80, '#000'], [1, '#0000']], true);
  wash(c, box(0, 0, surface.width, surface.height),
    [[0, '#0000'], [.11, '#000'], [.79, '#000'], [1, '#0000']]);
  softPortraits.set(image, surface);
  return surface;
}

function fitArt(ctx, image, x, y, w, h, ratio) {
  const iw = image.naturalWidth || image.width, ih = image.naturalHeight || image.height;
  if (!iw || !ih) return;
  const s = Math.min(w / iw, h / ih);
  ctx.drawImage(image, x - iw * s / 2, y + (h - ih * s) * ratio, iw * s, ih * s);
}

function rightLayout(x, y, w, m, compact) {
  const result = {};
  if (m.weapon) {
    const h = m.traits.length ? 244 : 183;
    result.weapon = box(x, y, w, h);
    result.traits = m.traits.length ? cells(box(x + 12, y + 178, w - 24, 0), m.traits.length, m.traits.length, 53, 10) : [];
    y += h + (m.gear.length ? 20 : 12);
  }
  if (m.gear.length) {
    const h = compact ? 134 : 120, gap = 11;
    const b = box(x, y, w, gridHeight(m.gear.length, 2, h, gap));
    result.gear = cells(b, m.gear.length, 2, h, gap);
    y = end(b) + 16;
  }
  const rows = [...m.sets, ...m.talents];
  if (rows.length) {
    const columns = rows.length === 1 ? 1 : 2, h = compact ? 44 : 35, gap = 6;
    const b = box(x, y, w, gridHeight(rows.length, columns, h, gap));
    result.tokens = {rows, cells: cells(b, rows.length, columns, h, gap)};
    y = end(b) + 10;
  }
  return {...result, bottom: y};
}

export function layoutPanorama(ctx, m, compact) {
  const width = compact ? 720 : 1680, margin = compact ? 24 : 34, inner = width - 2 * margin;
  const hero = box(0, 0, width, compact ? 573 : 700);
  const leftW = compact ? inner : 444;
  const top = compact ? hero.h + 18 : 38, attrH = compact ? 86 : 92;
  const attributes = cells(box(margin, top, leftW, attrH), m.attributes.length, 4, attrH, 13);
  const stats = [...m.core, ...m.readouts];
  const readouts = cells(box(margin, top + attrH + 22, leftW, 0), stats.length, compact ? 2 : 1, 45, compact ? 8 : 3);
  const afterStats = (readouts.length ? end(readouts.at(-1)) : top + attrH) + 15;
  const skillH = m.skills.length ? (compact ? 102 : 87) : 0;
  const right = rightLayout(compact ? margin : 1154, compact ? afterStats + skillH + 11 : 31,
    compact ? inner : width - 1154 - margin, m, compact);
  if (!compact) hero.h = Math.max(hero.h, afterStats + skillH + 23, right.bottom + 39);
  const skills = cells(box(margin, compact ? afterStats : hero.h - skillH - 24, leftW, 0),
    m.skills.length, 4, skillH, 9);
  const coreHeight = compact ? Math.max(right.bottom, afterStats + skillH) + (m.owner ? 47 : 22) : hero.h;
  let height = coreHeight, squad, notes;
  if (m.team.length) {
    squad = layoutSquad(box(margin, height + 44, inner, 0), m.team, compact);
    height = end(squad.b) + 19;
  }
  if (m.notes) {
    const rows = noteLines(ctx, m.notes, inner - 32, 21, compact ? 8 : 6);
    notes = {b: box(margin, height + 40, inner, 26 + rows.length * 29), rows};
    height = end(notes.b) + 20;
  }
  return {width, height, compact, margin, coreHeight, hero, attributes, stats, readouts, skills, right, squad, notes, model: m};
}

function backdrop(ctx, scene, asset) {
  const {width: w, height, hero: b, compact, model: m} = scene;
  const full = asset(m.heroArt) || asset(m.splash), portrait = asset(m.wide) || asset(m.art);
  const color = colors(full || portrait);
  const rgba = (tone, alpha) => 'rgba(' + tone.join(',') + ',' + alpha + ')';
  const tint = (base, intensity) => base.map((v, i) => Math.round(v * (1 - intensity) + color[i] * intensity));
  const h = b.h;
  wash(ctx, box(0, 0, w, height), [[0, '#111b23'], [.72, '#26363c'], [1, '#20282e']]);
  wash(ctx, b, [[0, rgba(tint([16, 26, 33], .36), 1)], [.61, rgba(tint([38, 58, 62], .45), 1)],
    [1, rgba(tint([145, 154, 153], .24), 1)]]);
  const glow = ctx.createRadialGradient(w * .48, h * .39, 32, w * .48, h * .39, h * .86);
  glow.addColorStop(0, rgba(tint([202, 212, 211], .24), .87));
  glow.addColorStop(.54, rgba(tint([148, 165, 163], .38), .35));
  glow.addColorStop(1, '#57696a00');
  rect(ctx, 0, 0, w, h, glow);
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 0, w, h); ctx.clip();
  if (full) {
    // A soft echo of the art behind the left column connects it to the central illustration.
    ctx.globalAlpha = .14;
    fitArt(ctx, full, w * .29, -h * .23, w * .99, h * 1.59, .33);
    ctx.globalAlpha = 1;
  }
  texture(ctx, w, h);
  const hasRight = Boolean(m.weapon || m.gear.length || m.sets.length || m.talents.length);
  const center = w * (compact ? .51 : hasRight ? .498 : .56);
  if (full) {
    // Si's scenery takes up more of the illustration than the character itself.
    const zoom = compact ? 1.22 : m.id === 'chr_0036_jsspsi' ? 1.58 : 1.35;
    fitArt(ctx, full, center, h * (1 - zoom) / 2, w * (compact ? 1.32 : hasRight ? .72 : .82), h * zoom, .46);
  } else {
    const softened = softenedPortrait(portrait);
    if (softened) fitArt(ctx, softened, center, -h * .037, w * (compact ? 1.25 : .66), h * 1.12, .35);
  }
  if (!compact) wash(ctx, b, [
    [0, '#0b171db6'], [.19, '#0e1b216e'], [.29, '#10191c26'], [.37, '#10191c00'],
    [.63, '#10191c00'], [.72, hasRight ? '#10191c35' : '#10191c00'],
    [1, hasRight ? '#11191fb3' : '#11191f34'],
  ], true);
  wash(ctx, b, [[0, '#07101518'], [.62, '#13202800'], [.79, '#15222a13'], [1, '#131b238b']]);
  ctx.restore();
  if (height > h) {
    wash(ctx, box(0, h, w, height - h), [[0, rgba(tint([35, 49, 54], .32), 1)], [.7, '#202c33'], [1, '#171f25']]);
    line(ctx, 0, h + .5, w, h + .5, m.accent + '46');
  }
}

function rarity(ctx, asset, count, x, y, size) {
  for (let i = 0; i < count; i++) {
    const b = box(x + i * (size - 1), y, size, size);
    if (!gameIcon(ctx, asset, 'rarity', b)) fit(ctx, '★', b.x, y + size - 2, size, size - 1, {color: WHITE});
  }
}

function identity(ctx, scene, asset, hit) {
  const {model: m, compact, hero: b, margin} = scene, y = end(b);
  const x = compact ? margin : 515, right = compact ? b.w - margin : 1119;
  const w = right - x, bar = box(x - 19, y - 81, w + 37, 81);
  wash(ctx, bar, [[0, '#16222a99'], [.25, '#17232a6f'], [.67, '#17232a4d'], [1, '#16222a00']], true);
  const chip = box(x, y - 128, 37, 37);
  panel(ctx, chip, m.elementColor + 'e8', 4);
  if (!gameIcon(ctx, asset, m.elementKey, box(x + 5, chip.y + 5, 27, 27)))
    fit(ctx, m.element, x + 49, y - 94, w - 230, 19, {color: WHITE, min: 14});
  rarity(ctx, asset, m.rarity, x + 49, y - 122, 22);
  gameIcon(ctx, asset, m.roleKey, box(x, y - 65, 41, 41));
  fit(ctx, m.operator, x + 55, y - 33, w - 248, 49, {color: WHITE, weight: 760, min: 28});
  fit(ctx, m.title && m.title !== m.operator ? m.title : m.role, x + 56, y - 12, w - 247, 18,
    {color: SOFT, min: 14, weight: 560});
  const progressX = right - 165;
  const marks = cells(box(progressX + 27, y - 112, 93, 16), 5, 5, 16, 2);
  gameIcon(ctx, asset, 'potential', box(progressX, y - 145, 44, 43), m.potential ? 1 : .55);
  fit(ctx, 'P' + m.potential, progressX + 51, y - 120, 51, 21,
    {color: m.potential ? m.accent : SOFT, weight: 750});
  marks.forEach((step, i) => {
    if (!gameIcon(ctx, asset, 'potential_step', box(step.x + 1, step.y + 3, 10, 10), i < m.potential ? 1 : .31))
      circle(ctx, step.x + 6, step.y + 8, 2.4, i < m.potential ? m.accent : '#e6eeee55');
    if (m.potentials[i]?.detail) hit(step, m.potentials[i]);
  });
  gameIcon(ctx, asset, 'elite' + m.promotion, box(right - 53, y - 155, 51, 49));
  fit(ctx, 'E' + m.promotion, right - 27, y - 94, 45, 16, {align: 'center', color: SOFT, weight: 690});
  fit(ctx, m.lv, progressX + 112, y - 29, 108, 57, {align: 'right', color: WHITE, weight: 760, min: 43});
  fit(ctx, 'LV.', right - 48, y - 64, 49, 14, {color: SOFT, weight: 690});
  fit(ctx, '/' + m.maxLv, right - 48, y - 30, 52, 29, {color: SOFT, weight: 630, min: 19});
}

function statsPanel(ctx, scene, asset, hit) {
  const {model: m, attributes, readouts, stats, compact} = scene;
  attributes.forEach((b, i) => {
    const row = m.attributes[i], {x, y, w, h} = b, cx = x + w / 2;
    panel(ctx, box(x, y + 23, w, h - 22), row.main ? '#111b22a4' : '#111c2574', 3);
    gameIcon(ctx, asset, row.key, box(cx - 18, y - 5, 36, 36));
    fit(ctx, row.value, cx, y + 60, w - 8, 32, {align: 'center', color: WHITE, min: 20, weight: 740});
    fit(ctx, row.bonus || row.label, cx, y + 83, w - 7, 15, {align: 'center',
      color: row.bonus ? m.accent : SOFT, min: 11, weight: 620});
    line(ctx, x + 1, end(b), x + w - 1, end(b), row.main ? '#ffe260' : row.secondary ? '#f2f6f6ad' : RULE, 2.3);
    if (row.detail) hit(b, row);
  });
  readouts.forEach((b, i) => {
    const row = stats[i], {x, y, w, h} = b;
    const icon = box(x + 2, y + 8, 29, 29);
    if (!gameIcon(ctx, asset, row.key, icon)) circle(ctx, x + 16, y + 23, 3.5, SOFT);
    const valueWidth = compact ? 90 : 104;
    fit(ctx, row.label, x + 39, y + 30, w - valueWidth - 43, compact ? 23 : 25,
      {color: WHITE, min: compact ? 17 : 19, weight: 620});
    fit(ctx, row.value, x + w - 3, y + 31, valueWidth, compact ? 27 : 30,
      {align: 'right', color: row.key === 'baseAttack' && row.bonus ? m.accent : WHITE, min: 19, weight: 740});
    line(ctx, x + 40, y + h, x + w, y + h, RULE);
    if (row.detail) hit(b, row);
  });
}

function liquid(ctx, x, y, r, color, time, offset, progress, active) {
  const level = y + r * (.55 - 1.14 * progress);
  const amplitude = r * (active ? .142 : .087);
  const phase = time * (active ? 3.8 : 2.45) + offset;
  const wave = (u, secondary = false) => level
    + Math.sin(u * (secondary ? 5.6 : 4.5) + phase * (secondary ? -1.09 : 1)) * amplitude
    + Math.cos(u * 4.8 - phase * .64) * amplitude * .33 - (secondary ? r * .12 : 0);
  const surface = (secondary, filled) => {
    ctx.beginPath();
    for (let i = 0; i <= 16; i++) {
      const u = i / 8 - 1, dx = x + u * r, dy = wave(u, secondary);
      if (i) ctx.lineTo(dx, dy);
      else ctx.moveTo(dx, dy);
    }
    if (filled) {
      ctx.lineTo(x + r, y + r); ctx.lineTo(x - r, y + r); ctx.closePath();
    }
  };
  surface(true, true);
  ctx.fillStyle = color + '61'; ctx.fill();
  surface(false, true);
  ctx.fillStyle = gradient(ctx, x, level - r * .2, x, y + r, [[0, color + 'e6'], [1, color + '7a']]);
  ctx.fill();
  surface(false, false);
  ctx.strokeStyle = '#f0ffffbb'; ctx.lineWidth = active ? 1.7 : 1.1; ctx.stroke();
  ctx.lineWidth = 1;
  for (let j = 0; j < (active ? 6 : 4); j++) {
    const u = -.76 + j * .29, depth = ((time * (.37 + j * .035) + offset * .13 + j * .31) % 1);
    const py = y + r * .91 - depth * (y + r * .91 - wave(u) - 3);
    const alpha = Math.round((1 - depth) * 104 + 31).toString(16).padStart(2, '0');
    circle(ctx, x + r * u + Math.sin(phase + j) * 2.9, py, 1.3 + (j % 3) * .54, '#efffff' + alpha);
  }
}

function drawPanoramaSkills(ctx, scene, asset, time = 0, hot = '') {
  const {model: m, skills, compact} = scene;
  ctx.textBaseline = 'alphabetic';
  skills.forEach((b, i) => {
    const row = m.skills[i], r = compact ? 32 : 34, x = b.x + b.w / 2, y = b.y + 37;
    const active = row.id === hot, ultimate = row.id === 'ultimate';
    const progress = Math.max(.14, Math.min(1, (row.level || 1) / (row.maxLevel || 12) + (ultimate ? .19 : 0)));
    circle(ctx, x, y, r + 2, ultimate ? m.elementColor + '45' : '#101b23bb',
      active ? m.elementColor : '#f4f9f5dc', active ? 2.6 : 1.8);
    ctx.save();
    ctx.beginPath(); ctx.arc(x, y, r - 3, 0, Math.PI * 2); ctx.clip();
    liquid(ctx, x, y, r, m.elementColor, time, i * 1.42, progress, active);
    ctx.restore();
    if (!contain(ctx, asset(row.icon), box(x - 20, y - 21, 40, 40)) &&
        !(row.id === 'basic' && gameIcon(ctx, asset, 'baseAttack', box(x - 19, y - 19, 38, 38))))
      glyph(ctx, row.id, x - 21, y - 21, 42, WHITE);
    const rank = box(x + 11, y + 14, row.rank.length > 1 ? 34 : 28, 25);
    panel(ctx, rank, '#1d272de8', 9);
    fit(ctx, row.rank, rank.x + rank.w / 2, rank.y + 18, rank.w - 4, 17, {align: 'center', color: WHITE});
    if (compact) fit(ctx, row.short, x, b.y + 94, b.w - 5, 21,
      {align: 'center', color: WHITE, min: 14, weight: 620});
  });
}

function stripe(ctx, x, y, w, h, color) {
  const cut = Math.min(h * .58, w * .49);
  ctx.beginPath();
  ctx.moveTo(x + cut, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w - cut, y + h);
  ctx.lineTo(x, y + h); ctx.closePath(); ctx.fillStyle = color; ctx.fill();
}

function drawWeapon(ctx, scene, asset, hit) {
  const {model: m, right: {weapon: b, traits}} = scene, {x, y, w} = b, row = m.weapon;
  const pane = box(x, y + 83, w, b.h - 83);
  panel(ctx, pane, gradient(ctx, x, pane.y, x + w, end(b), [[0, '#1821279e'], [1, '#151c23ce']]));
  const picture = box(x + w - 143, y - 18, 147, 140);
  if (!contain(ctx, asset(row.icon), picture)) glyph(ctx, 'basic', picture.x + 39, picture.y + 23, 76, SOFT);
  fit(ctx, row.label, x + 5, y + 33, w - 154, 32, {color: WHITE, min: 21, weight: 720});
  rect(ctx, x + w - 153, y + 9, 4, 25, m.accent);
  rarity(ctx, asset, row.rarity, x + 7, y + 46, 18);
  gameIcon(ctx, asset, 'potential', box(x + 12, y + 96, 39, 39), row.potential ? 1 : .54);
  fit(ctx, 'P' + row.potential, x + 56, y + 123, 53, 23, {color: row.potential ? m.accent : SOFT, weight: 730});
  fit(ctx, row.lv, x + 183, y + 125, 81, 46, {align: 'right', color: WHITE, min: 32, weight: 760});
  fit(ctx, '/' + row.maxLv, x + 187, y + 124, 49, 22, {color: SOFT, min: 17, weight: 630});
  fit(ctx, 'B' + row.breakthrough, x + 252, y + 123, 42, 17, {color: SOFT, weight: 680});
  if (row.attack) {
    gameIcon(ctx, asset, 'baseAttack', box(x + 14, y + 143, 22, 22));
    fit(ctx, row.attack, x + 45, y + 162, 76, 23, {color: WHITE, min: 16, weight: 730});
  }
  if (traits.length) {
    const badge = box(x + w - 53, y + 127, 42, 42);
    panel(ctx, badge, '#10171eeb', 5);
    ctx.save();
    ctx.globalAlpha *= row.essenceActive ? 1 : .66;
    if (!contain(ctx, asset(row.essenceIcon), box(badge.x + 4, badge.y + 4, 34, 34))) {
      const cx = badge.x + badge.w / 2, cy = badge.y + badge.h / 2;
      circle(ctx, cx, cy, 11.5, '#32464d', m.accent, 1.5);
      circle(ctx, cx, cy, 5, m.accent);
    }
    ctx.restore();
    if (row.essenceActive) line(ctx, badge.x + 5, end(badge) - 1, badge.x + badge.w - 5, end(badge) - 1, '#ffe25b', 2);
    fit(ctx, m.labels.essence, badge.x - 8, y + 156, w - 164, 18,
      {align: 'right', color: SOFT, min: 13, weight: 620});
  }
  hit(box(x, y, w, traits.length ? 169 : b.h), row);
  traits.forEach((b, i) => {
    const t = m.traits[i], {x, y, w} = b, stride = (w - 10) / t.cap;
    panel(ctx, box(x, y, w, 15), '#111a20d9', 7);
    for (let j = 0; j < t.cap; j++)
      stripe(ctx, x + 5 + j * stride, y + 4, stride - 1.25, 7, j < t.rank ? (j < 3 ? WHITE : '#ffe25b') : '#e2edef30');
    const hasIcon = t.key && gameIcon(ctx, asset, t.key, box(x + 2, y + 24, 21, 21));
    const label = t.value || t.short;
    fit(ctx, label, x + (hasIcon ? 29 : 3), y + 42, w - (hasIcon ? 33 : 6),
      t.value ? 22 : 17, {color: WHITE, min: 13, weight: t.value ? 730 : 630});
    if (t.detail) hit(b, t);
  });
}

function drawGear(ctx, b, item, m, asset, hit) {
  const {x, y, w, h} = b;
  // More specific hit areas are placed after the tile, so they take pointer priority.
  hit(b, item);
  panel(ctx, b, gradient(ctx, x, y, x + w, end(b), [[0, '#536164a4'], [.42, '#334048a8'], [1, '#1a2228d9']]), 4);
  rect(ctx, x, y + 1, 3, h - 2, '#ffe15b');
  const icon = box(x + 4, y + 27, 80, h - 46);
  if (!contain(ctx, asset(item.icon), icon)) glyph(ctx, 'gear', x + 24, y + 41, 46, SOFT);
  if (item.defense) {
    const badge = box(x + 9, y + 7, 70, 24);
    panel(ctx, badge, '#162127a9', 4);
    gameIcon(ctx, asset, 'defense', box(x + 13, y + 9, 18, 18));
    fit(ctx, item.defense.value, x + 36, y + 24, 37, 17, {color: WHITE, min: 13, weight: 680});
    hit(badge, item.defense);
  }
  const rowHeight = (h - 28) / Math.max(3, item.modifiers.length);
  item.modifiers.forEach((row, i) => {
    const area = box(x + 83, y + 5 + i * rowHeight, w - 88, rowHeight - 1);
    const sy = area.y + Math.max(0, (area.h - 23) / 2);
    const sx = area.x + 5;
    if (!gameIcon(ctx, asset, row.key, box(sx, sy, 23, 23))) circle(ctx, sx + 10, sy + 11, 2.7, SOFT);
    fit(ctx, row.value, x + w - 10 - (row.cap ? 27 : 0), sy + 18, w - 126 - (row.cap ? 27 : 0), 22,
      {align: 'right', color: WHITE, min: 13, weight: 730});
    for (let j = 0; j < row.cap; j++) {
      const gap = 5;
      rect(ctx, x + w - 9 - (row.cap - j) * gap, sy + 8, 2.5, 6, j < row.rank ? m.elementColor : '#e3f6fa55');
    }
    hit(area, row);
  });
  panel(ctx, box(x + 3, end(b) - 20, w - 3, 20), '#17212589', 3);
  fit(ctx, item.label, x + 9, end(b) - 5, w - 16, 15, {color: WHITE, min: 12, weight: 600});
}

function tokens(ctx, block, m, compact, asset, hit) {
  block?.cells.forEach((b, i) => {
    const row = block.rows[i], icon = box(b.x + 5, b.y + 3, b.h - 6, b.h - 6);
    panel(ctx, b, '#1620288e', 4);
    if (!contain(ctx, asset(row.icon), icon)) circle(ctx, icon.x + icon.w / 2, icon.y + icon.h / 2, 3.2, m.accent);
    fit(ctx, row.label, b.x + b.h + 3, b.y + b.h / 2 + 6, b.w - b.h - 10, compact ? 20 : 17,
      {color: SOFT, min: 13, weight: 650});
    if (row.detail) hit(b, row);
  });
}

function section(ctx, b, title, accent) {
  rect(ctx, b.x, b.y - 22, 13, 2, accent);
  fit(ctx, title, b.x + 22, b.y - 14, b.w - 25, 22, {color: WHITE, min: 17, weight: 690});
  line(ctx, b.x, b.y - 6, b.x + b.w, b.y - 6, RULE);
}

function drawPanoramaBackdrop(ctx, scene, asset) {
  const {width, height, compact} = scene;
  ctx.clearRect(0, 0, width, height);
  ctx.save();
  try {
    round(ctx, box(0, 0, width, height), compact ? 15 : 21);
    ctx.clip();
    ctx.imageSmoothingQuality = 'high';
    backdrop(ctx, scene, asset);
  } finally {
    ctx.restore();
  }
}

function drawPanoramaDetails(ctx, scene, asset, hit, drawSkills = true) {
  const {width, height, compact, margin, model: m, right, squad, notes} = scene;
  ctx.save();
  try {
    round(ctx, box(0, 0, width, height), compact ? 15 : 21);
    ctx.clip();
    ctx.textBaseline = 'alphabetic';
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    statsPanel(ctx, scene, asset, hit);
    if (drawSkills) drawPanoramaSkills(ctx, scene, asset);
    scene.skills.forEach((b, i) => {
      const row = m.skills[i];
      if (row.detail) hit(b, {...row, kind: 'skill'});
    });
    identity(ctx, scene, asset, hit);
    if (right.weapon) drawWeapon(ctx, scene, asset, hit);
    right.gear?.forEach((b, i) => drawGear(ctx, b, m.gear[i], m, asset, hit));
    tokens(ctx, right.tokens, m, compact, asset, hit);
    if (m.owner) {
      const h = compact ? 35 : 28, x = compact ? margin : 1154, w = width - margin - x;
      wash(ctx, box(x, scene.coreHeight - h, w, h),
        [[0, '#202a2e00'], [.45, '#18222973'], [1, '#182229aa']], true);
      fit(ctx, m.owner, width - margin, scene.coreHeight - (compact ? 11 : 9), w, compact ? 23 : 17,
        {color: SOFT, align: 'right', weight: 600, min: 13});
    }
    if (squad) {
      section(ctx, squad.b, m.labels.team, m.accent);
      drawSquad(ctx, squad, asset, hit);
    }
    if (notes) {
      section(ctx, notes.b, m.labels.notes, m.accent);
      panel(ctx, notes.b, '#131c229e', 7);
      notes.rows.forEach((row, i) => fit(ctx, row, notes.b.x + 16, notes.b.y + 29 + i * 29,
        notes.b.w - 32, 21, {weight: 580, color: SOFT}));
      hit(notes.b, {label: m.labels.notes, detail: m.notes});
    }
  } finally {
    ctx.restore();
  }
}

export function drawPanorama(ctx, scene, asset, hit = () => {}) {
  drawPanoramaBackdrop(ctx, scene, asset);
  drawPanoramaDetails(ctx, scene, asset, hit);
}

export function createPanoramaPreview(stage, canvas) {
  return mountPanoramaMotion(stage, canvas, {
    backdrop: drawPanoramaBackdrop, details: drawPanoramaDetails, skills: drawPanoramaSkills,
    art: ({model: m}, asset) => asset(m.heroArt) || asset(m.splash) || asset(m.wide) || asset(m.art),
  });
}
