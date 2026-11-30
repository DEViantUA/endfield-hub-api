// AIC Expedition: one composition for the builder, published card and PNG.
import {SIGNAL, INK, MUTED, box, cells, end, polygon, cut, line, rect, gradient, fit, noteLines,
  gridHeight, contain, cover, glyph, emblem, rail, layoutSquad, drawSquad, drawTags} from './card-scene.mjs?v=2';
import {gameIcon} from './game-icons.mjs';

const BASE = '#121417', PANEL = '#1c2024', RULE = '#3c444b', FAINT = '#e4ebf715';

export function layoutExpedition(ctx, m, compact) {
  const width = compact ? 720 : 1440, margin = compact ? 22 : 27, span = width - 2 * margin;
  const start = 73, artW = compact ? width : 779;
  const right = compact ? margin : artW, asideW = width - margin - right;
  const art = box(0, start, artW, compact ? 462 : 551);
  let y = compact ? end(art) + 21 : start + 29;
  const blocks = [];
  const add = (kind, title, rows, columns, rowHeight, x = right, w = asideW, spacing = 8) => {
    if (!rows?.length) return;
    const b = box(x, y + (title ? 29 : 0), w, gridHeight(rows.length, columns, rowHeight, spacing));
    blocks.push({kind, title, b, rows, cells: cells(b, rows.length, columns, rowHeight, spacing)});
    y = end(b) + (title ? 15 : 9);
  };
  add('core', m.labels.stats, m.core, 2, 82);
  add('attributes', '', m.attributes, 4, 58);
  if (m.weapon) {
    add('weapon', m.labels.weapon, [m.weapon], 1, 86);
    add('traits', '', m.traits, m.traits.length, 42);
  }
  add('skills', m.labels.skills, m.skills, 2, 72);
  if (m.talents?.length) add('talents', m.labels.talents, m.talents, Math.min(2, m.talents.length), 35);
  if (!compact) {
    art.h = Math.max(art.h, y - start + 8);
    y = end(art) + 17;
  }
  add('gear', m.labels.gear, m.gear, compact ? 2 : 4, 75, margin, span);
  if (m.sets.length) add('sets', '', m.sets, Math.min(m.sets.length, compact ? 2 : 3), 35, margin, span);
  if (m.team.length) {
    const squad = layoutSquad(box(margin, y + 30, span, 0), m.team, compact);
    blocks.push({kind: 'squad', title: m.labels.team, b: squad.b, squad});
    y = end(squad.b) + 15;
  }
  if (m.notes) {
    const lines = noteLines(ctx, m.notes, span - 26, 19, compact ? 7 : 5);
    const b = box(margin, y + 29, span, lines.length * 24 + 15);
    blocks.push({kind: 'notes', title: m.labels.notes, b, lines});
    y = end(b) + 15;
  }
  return {width, height: y + 47, compact, margin, art, blocks, model: m};
}

function ticks(ctx, b, accent) {
  const y = end(b) - 15;
  for (let i = 0; i < 17; i++) {
    const x = b.x + 29 + i * 9;
    line(ctx, x, y - (i % 4 ? 4 : 8), x, y, i % 4 ? FAINT : accent + '66');
  }
}

function background(ctx, scene) {
  const {width, height, margin, model: m} = scene;
  rect(ctx, 0, 0, width, height, BASE);
  rect(ctx, 0, 0, width, height, gradient(ctx, 0, 0, width, height, [[0, '#22262c'], [.52, BASE], [1, '#0b0e10']]));
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 74, width, height - 74); ctx.clip();
  for (let x = -height; x < width; x += 59) line(ctx, x, height, x + height * .65, 74, '#c2c6d208');
  ctx.restore();
  rect(ctx, 0, 0, width, 72, '#0c0f11');
  emblem(ctx, margin, 21);
  fit(ctx, 'ENDFIELD', margin + 43, 43, 186, 28, {weight: 925, min: 24});
  line(ctx, margin + 192, 25, margin + 192, 48, RULE);
  fit(ctx, 'AIC / EXPEDITION', margin + 205, 42, 226, 19, {color: INK, mono: true, weight: 760, min: 14});
  polygon(ctx, [[width - 172, 0], [width, 0], [width, 72], [width - 218, 72]], SIGNAL);
  fit(ctx, 'TALOS-II', width - 32, 43, 134, 23, {align: 'right', mono: true, color: '#191a11', weight: 900});
  line(ctx, 0, 72, width, 72, '#dfcf696b');
  if (!scene.compact) fit(ctx, m.code, width - 247, 42, 148, 17, {color: MUTED, align: 'right', mono: true});
}

function potential(ctx, b, m, asset, hit) {
  cut(ctx, b, 10, '#0e1117e8', '#ffffff2a');
  const center = b.x + b.w / 2;
  gameIcon(ctx, asset, 'potential', box(center - 38, b.y + 9, 76, 76));
  fit(ctx, 'P' + m.potential, center, b.y + 57, 52, 25,
    {align: 'center', mono: true, weight: 900, color: m.potential ? SIGNAL : INK});
  const w = (b.w - 14) / 5;
  for (let i = 0; i < 5; i++) {
    const mark = box(b.x + 7 + i * w, b.y + 88, w, 23);
    const on = i < m.potential;
    if (on) rect(ctx, mark.x + 2, mark.y, mark.w - 4, mark.h, '#ffe45d21');
    if (!gameIcon(ctx, asset, 'potential_step', box(mark.x + 4, mark.y + 5, mark.w - 8, 13), on ? 1 : .24))
      fit(ctx, String(i + 1), mark.x + w / 2, mark.y + 16, mark.w, 13, {align: 'center', color: on ? SIGNAL : MUTED});
    rect(ctx, mark.x + 4, end(mark) - 1, mark.w - 8, 1, on ? SIGNAL : RULE);
    if (m.potentials[i]?.detail) hit(mark, m.potentials[i]);
  }
}

function hero(ctx, scene, asset, hit) {
  const b = scene.art, {x, y, w, h} = b, {model: m, compact, margin} = scene;
  const fade = compact ? 9 : 65, bottom = end(b);
  ctx.save();
  polygon(ctx, [[x, y], [x + w, y], [x + w - fade, bottom], [x, bottom]], null);
  ctx.clip();
  rect(ctx, x, y, w, h, gradient(ctx, x, y, x + w, bottom, [[0, '#2f343c'], [.38, m.accent + '53'], [.86, '#161c23'], [1, BASE]]));
  // A slanted scan plane and the native splash sprite stay separate from the text.
  polygon(ctx, [[x + w * .61, y], [x + w * .9, y], [x + w * .52, bottom], [x + w * .23, bottom]], '#aab8c00c');
  polygon(ctx, [[x + w * .23, y], [x + w * .28, y], [x + w * .69, bottom], [x + w * .64, bottom]], '#edf3ff13');
  const cx = x + w * .53, cy = y + h * .41;
  for (const [i, r] of [h * .2, h * .29, h * .38].entries()) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, -.47 + i * .36, 4.72 + i * .26);
    ctx.strokeStyle = i === 1 ? m.accent + '7c' : '#e0e8fd31';
    ctx.stroke();
  }
  line(ctx, x + 24, cy, x + w - 18, cy, FAINT);
  line(ctx, cx, y + 15, cx, bottom - 56, FAINT);
  for (const [mx, my] of [[.16, .26], [.86, .23], [.81, .53], [.23, .61]]) {
    line(ctx, x + mx * w - 6, y + my * h, x + mx * w + 6, y + my * h, '#e1ecfc61');
    line(ctx, x + mx * w, y + my * h - 6, x + mx * w, y + my * h + 6, '#e1ecfc61');
  }
  const full = asset(m.splash), wide = asset(m.wide);
  if (full) {
    contain(ctx, full, box(x - 5, y + 5, w - (compact ? 0 : 35), h - (compact ? 34 : 10)));
  } else if (wide) {
    contain(ctx, wide, box(x + 17, y + 11, w - 38, h * .77));
  } else {
    const thumb = asset(m.art);
    if (thumb) cover(ctx, thumb, box(x + w * .45, y + 18, w * .48, h * .8), .5, .32);
  }
  rect(ctx, x, y, w, h, gradient(ctx, x, y + h * .52, x, bottom,
    [[0, '#0d111500'], [.57, '#0d1115b8'], [1, '#0e1216']]));
  rect(ctx, x, y, w, h, gradient(ctx, x + w * .8, y, x + w, y,
    [[0, '#11141700'], [1, '#121417e8']]));
  ctx.restore();
  line(ctx, 1, bottom, w - fade, bottom, m.accent + '65');
  line(ctx, w - fade, bottom, w, y, m.accent + '51');
  const left = margin + 6, nameW = w - left - (compact ? 137 : 172);
  rect(ctx, left - 4, y + 14, 124, 29, '#0e1117b5');
  rail(ctx, left + 1, y + 24, 23, 6, SIGNAL);
  fit(ctx, m.code, left + 32, y + 34, 93, 15, {mono: true, color: INK});
  const base = bottom - 115;
  gameIcon(ctx, asset, m.elementKey, box(left, base - 22, 23, 23));
  fit(ctx, m.element, left + 29, base - 5, 150, 17, {color: m.elementColor, weight: 850, min: 14});
  const roleX = left + Math.min(146, Math.max(110, nameW * .29));
  gameIcon(ctx, asset, m.roleKey, box(roleX, base - 22, 23, 23));
  fit(ctx, m.role, roleX + 29, base - 5, nameW - roleX + left - 24, 17, {color: MUTED, weight: 760, min: 13});
  fit(ctx, m.operator, left - 1, base + 49, nameW, compact ? 57 : 66, {weight: 920, min: 33});
  const badges = [
    ['level', 'LV. ' + m.lv, 113, INK],
    ['elite' + m.promotion, 'E' + m.promotion, 76, INK],
    ['rarity', m.rarity + '★', 82, SIGNAL],
  ];
  let dx = left;
  for (const [key, label, width, color] of badges) {
    const badge = box(dx, base + 63, width, 29);
    cut(ctx, badge, 6, '#252a31', '#ffffff22');
    gameIcon(ctx, asset, key, box(dx + 6, badge.y + 4, 21, 21));
    fit(ctx, label, dx + 33, badge.y + 20, width - 39, 16, {color, mono: true, min: 14});
    dx += width + 6;
  }
  fit(ctx, [m.title && m.title !== m.operator && m.title, m.owner].filter(Boolean).join('  /  '),
    left, bottom - 7, nameW, 14, {color: MUTED, min: 12, weight: 650});
  potential(ctx, box(w - (compact ? 123 : 158), bottom - 141, 109, 121), m, asset, hit);
  ticks(ctx, box(w - (compact ? 168 : 203), bottom - 29, 158, 35), m.accent);
}

function section(ctx, b, title) {
  if (!title) return;
  line(ctx, b.x, b.y - 5, b.x + b.w, b.y - 5, RULE);
  polygon(ctx, [[b.x, b.y - 21], [b.x + 14, b.y - 21], [b.x + 6, b.y - 10], [b.x, b.y - 10]], SIGNAL);
  fit(ctx, title, b.x + 22, b.y - 11, b.w - 82, 17, {color: INK, mono: true, weight: 880, min: 14});
  rail(ctx, b.x + b.w - 33, b.y - 18, 32, 5, '#aab0ba61');
}

function readout(ctx, b, row, m, asset, core) {
  const {x, y, w, h} = b;
  const fill = row.main || core ? m.accent + (core ? '1b' : '26') : PANEL;
  cut(ctx, b, 7, fill, core || row.main ? m.accent + '70' : RULE);
  gameIcon(ctx, asset, row.key, box(x + 10, y + (core ? 13 : 10), core ? 27 : 18, core ? 27 : 18));
  fit(ctx, row.label, x + (core ? 45 : 34), y + (core ? 30 : 24), w - (core ? 54 : 41), core ? 18 : 14,
    {color: MUTED, min: 11});
  fit(ctx, row.value, x + 12, end(b) - (core ? 9 : 8), w - 23, core ? 38 : 25,
    {color: row.main ? m.accent : INK, weight: 850, mono: true, min: core ? 28 : 18});
}

function weapon(ctx, b, row, m, asset, hit) {
  const {x, y, w, h} = b;
  cut(ctx, b, 12, gradient(ctx, x, y, x + w, y, [[0, m.accent + '32'], [.32, '#252a31'], [1, '#15181d']]), RULE);
  const ib = box(x + 7, y + 6, 98, h - 12);
  cut(ctx, ib, 10, '#0d1015', '#4e545b');
  if (!contain(ctx, asset(row.icon), box(ib.x + 8, ib.y + 5, ib.w - 16, ib.h - 10))) glyph(ctx, 'basic', x + 32, y + 20, 43, m.accent);
  const atk = row.attack ? 143 : 14;
  fit(ctx, row.label, x + 119, y + 35, w - 123 - atk, 30, {weight: 900, min: 19});
  fit(ctx, row.progress, x + 121, y + 61, w - 123 - atk, 18, {color: MUTED, mono: true, min: 13});
  if (row.attack) {
    line(ctx, x + w - atk, y + 12, x + w - atk, end(b) - 12, RULE);
    fit(ctx, row.attackLabel, x + w - 14, y + 25, atk - 22, 14, {align: 'right', color: MUTED, min: 11});
    fit(ctx, row.attack, x + w - 14, y + 61, atk - 22, 35, {align: 'right', color: m.accent, mono: true, min: 26});
  }
  hit(b, row);
}

function skill(ctx, b, row, m, asset, hit) {
  const {x, y, w, h} = b, ultimate = row.id === 'ultimate';
  const accent = ultimate ? SIGNAL : m.accent;
  cut(ctx, b, 8, ultimate ? '#322d1b' : PANEL, ultimate ? '#7a6c3b' : RULE);
  const icon = box(x + 9, y + 14, 43, 43);
  if (!contain(ctx, asset(row.icon), icon)) glyph(ctx, row.id, icon.x, icon.y, icon.w, accent);
  line(ctx, x + 59, y + 9, x + 59, end(b) - 9, accent + '62');
  fit(ctx, row.label, x + 68, y + 31, w - 124, 20, {weight: 880, min: 15});
  fit(ctx, row.meta, x + 68, y + 55, w - 77, 16, {color: MUTED, min: 13});
  cut(ctx, box(x + w - 48, y + 9, 39, 26), 5, ultimate ? SIGNAL : '#11151a');
  fit(ctx, row.rank, x + w - 29, y + 28, 36, 16, {align: 'center', mono: true, color: ultimate ? '#161711' : accent});
  if (row.detail) hit(b, row);
}

function gear(ctx, b, row, m, asset, hit) {
  const {x, y, w, h} = b;
  cut(ctx, b, 7, PANEL, RULE);
  const ib = box(x + 6, y + 5, 64, h - 10);
  if (!contain(ctx, asset(row.icon), ib)) glyph(ctx, 'gear', x + 18, y + 20, 36, m.accent);
  fit(ctx, row.meta, x + 80, y + 27, w - 87, 16, {mono: true, color: m.accent, min: 12});
  fit(ctx, row.label, x + 80, y + 56, w - 89, 23, {weight: 850, min: 16});
  hit(b, row);
}

export function drawExpedition(ctx, scene, asset, hit = () => {}) {
  const {width, height, margin, model: m} = scene;
  ctx.textBaseline = 'alphabetic';
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  background(ctx, scene);
  hero(ctx, scene, asset, hit);
  for (const block of scene.blocks) {
    section(ctx, block.b, block.title);
    if (block.kind === 'squad') drawSquad(ctx, block.squad, asset, hit);
    else if (block.kind === 'notes') {
      cut(ctx, block.b, 6, PANEL, RULE);
      block.lines.forEach((row, i) => fit(ctx, row, block.b.x + 13, block.b.y + 24 + i * 24,
        block.b.w - 26, 19, {weight: 550, color: MUTED}));
      hit(block.b, {label: m.labels.notes, detail: m.notes});
    } else if (['sets', 'talents'].includes(block.kind)) drawTags(ctx, block, m.accent, hit, asset);
    else block.cells.forEach((b, i) => {
      const row = block.rows[i];
      if (block.kind === 'weapon') weapon(ctx, b, row, m, asset, hit);
      else if (block.kind === 'skills') skill(ctx, b, row, m, asset, hit);
      else if (block.kind === 'gear') gear(ctx, b, row, m, asset, hit);
      else if (block.kind === 'traits') {
        cut(ctx, b, 5, PANEL, RULE);
        fit(ctx, row.short, b.x + 10, b.y + 25, b.w - 48, 16, {min: 12, color: MUTED});
        fit(ctx, String(row.rank), b.x + b.w - 12, b.y + 25, 33, 18, {align: 'right', mono: true, color: m.accent});
        if (row.detail) hit(b, row);
      } else {
        readout(ctx, b, row, m, asset, block.kind === 'core');
        if (row.detail) hit(b, row);
      }
    });
  }
  rect(ctx, 0, height - 37, width, 37, '#0d1012');
  line(ctx, 0, height - 37, width, height - 37, RULE);
  rail(ctx, margin, height - 24, 48, 8, SIGNAL);
  fit(ctx, 'AIC / EXPEDITION', margin + 62, height - 14, 200, 14, {color: MUTED, mono: true});
  fit(ctx, 'ENDFIELD  /  ' + m.version, width - margin, height - 14, 220, 15,
    {align: 'right', color: MUTED, mono: true});
}
