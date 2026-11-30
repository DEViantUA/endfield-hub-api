// Canvas composition shared by the preview and the PNG export.
import {gameIcon} from './game-icons.mjs';

const SIGNAL = '#ffdf52', INK = '#f7f7f1', MUTED = '#aeb5be';
const SANS = 'system-ui, sans-serif', MONO = 'ui-monospace, monospace';

const box = (x, y, w, h) => ({x, y, w, h});
const end = b => b.y + b.h;

function polygon(ctx, points, fill, stroke) {
  ctx.beginPath();
  ctx.moveTo(...points[0]);
  for (const point of points.slice(1)) ctx.lineTo(...point);
  ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
}

function cut(ctx, b, notch, fill, stroke) {
  const {x, y, w, h} = b;
  polygon(ctx, [[x, y], [x + w - notch, y], [x + w, y + notch],
    [x + w, y + h], [x + notch, y + h], [x, y + h - notch]], fill, stroke);
}

function line(ctx, x, y, x2, y2, color, width = 1) {
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x2, y2);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.stroke();
  ctx.lineWidth = 1;
}

function rect(ctx, x, y, w, h, fill) {
  ctx.fillStyle = fill;
  ctx.fillRect(x, y, w, h);
}

function gradient(ctx, x, y, x2, y2, stops) {
  const g = ctx.createLinearGradient(x, y, x2, y2);
  stops.forEach(([at, color]) => g.addColorStop(at, color));
  return g;
}

function font(ctx, size, weight, mono) {
  ctx.font = `${weight} ${size}px ${mono ? MONO : SANS}`;
}

function fit(ctx, value, x, y, width, size, {
  color = INK, weight = 700, mono = false, min = size, align = 'left',
} = {}) {
  let text = String(value ?? '').replace(/\s+/g, ' ').trim();
  if (!text || width <= 0) return;
  font(ctx, size, weight, mono);
  const measured = ctx.measureText(text).width;
  if (measured > width && size > min) {
    size = Math.max(min, Math.floor(size * width / measured));
    font(ctx, size, weight, mono);
  }
  if (ctx.measureText(text).width > width) {
    const chars = [...text];
    let low = 0, high = chars.length;
    while (low < high) {
      const middle = Math.ceil((low + high) / 2);
      if (ctx.measureText(chars.slice(0, middle).join('') + '…').width <= width) low = middle;
      else high = middle - 1;
    }
    text = chars.slice(0, low).join('').trimEnd() + '…';
  }
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.fillText(text, x, y);
  ctx.textAlign = 'left';
}

function noteLines(ctx, text, width, size, limit) {
  font(ctx, size, 550, false);
  const lines = [];
  let row = '';
  // Break at whitespace where available, including long names and CJK text.
  for (const char of text) {
    if (char === '\n') {
      lines.push(row.trim());
      row = '';
    } else if (row && ctx.measureText(row + char).width > width) {
      const at = row.lastIndexOf(' ');
      lines.push((at > row.length / 2 ? row.slice(0, at) : row).trim());
      row = at > row.length / 2 ? row.slice(at + 1) + char : char;
    } else {
      row += char;
    }
    if (lines.length >= limit) {
      lines[limit - 1] += '…';
      return lines;
    }
  }
  if (row.trim()) lines.push(row.trim());
  return lines;
}

function cells(b, length, columns, height, gap = 10) {
  const w = (b.w - (columns - 1) * gap) / columns;
  return Array.from({length}, (_, i) => box(
    b.x + (i % columns) * (w + gap), b.y + Math.floor(i / columns) * (height + gap), w, height,
  ));
}

function gridHeight(length, columns, height, gap = 10) {
  return Math.ceil(length / columns) * (height + gap) - gap;
}

export function layoutCard(ctx, model, compact) {
  const width = compact ? 720 : 1280, margin = compact ? 20 : 22;
  const bodyWidth = width - margin * 2;
  const top = 67;
  const artWidth = compact ? bodyWidth : 397;
  const right = compact ? margin : margin + artWidth + 19;
  const mainWidth = width - margin - right;
  const blocks = [];
  let y = compact ? top + 275 : top;
  const add = (kind, title, rows, columns, rowHeight, x = right, w = mainWidth) => {
    if (!rows.length) return;
    const b = box(x, y + 26, w, gridHeight(rows.length, columns, rowHeight));
    blocks.push({kind, title, b, rows, cells: cells(b, rows.length, columns, rowHeight)});
    y = end(b) + 15;
  };
  if (model.weapon) {
    add('weapon', model.labels.weapon, [model.weapon], 1, 86);
    if (model.traits.length) {
      const b = box(right, y - 8, mainWidth, 35);
      blocks.push({kind: 'traits', b, rows: model.traits, cells: cells(b, model.traits.length, model.traits.length, 35)});
      y = end(b) + 13;
    }
  }
  const {core, attributes} = model;
  add('core', model.labels.stats, core, Math.max(1, core.length), 81);
  if (attributes.length) {
    const b = box(right, y + (core.length ? -8 : 26), mainWidth, 57);
    blocks.push({kind: 'attributes', title: core.length ? '' : model.labels.stats, b, rows: attributes,
      cells: cells(b, attributes.length, attributes.length, 57)});
    y = end(b) + 15;
  }
  add('skills', model.labels.skills, model.skills, compact ? 2 : 4, compact ? 83 : 101);
  add('talents', model.labels.talents, model.talents, compact ? 2 : Math.min(3, model.talents.length), 35);
  if (!compact) y = Math.max(y, top + 330);
  const art = box(margin, top, artWidth, compact ? 260 : y - top - 15);
  // Lower equipment rows use the full width on both layouts.
  add('gear', model.labels.gear, model.gear, compact ? Math.min(2, model.gear.length) : Math.min(4, model.gear.length),
    65, margin, bodyWidth);
  if (model.sets.length) {
    const b = box(margin, y - 7, bodyWidth, 35);
    blocks.push({kind: 'sets', b, rows: model.sets, cells: cells(b, model.sets.length, model.sets.length, 35)});
    y = end(b) + 15;
  }
  if (model.team.some(member => member.unit)) {
    const b = box(margin, y + 26, bodyWidth, 0);
    const squad = layoutSquad(b, model.team, compact);
    blocks.push({kind: 'squad', title: model.labels.team, b: squad.b, squad});
    y = end(squad.b) + 15;
  } else add('team', model.labels.team, model.team, compact ? Math.min(2, model.team.length) : model.team.length,
    66, margin, bodyWidth);
  if (model.notes) {
    const size = compact ? 22 : 20;
    const lines = noteLines(ctx, model.notes, bodyWidth - 30, size, compact ? 7 : 5);
    const b = box(margin, y + 26, bodyWidth, 22 + lines.length * (size + 6));
    blocks.push({kind: 'notes', title: model.labels.notes, b, lines, size});
    y = end(b) + 15;
  }
  return {width, height: y + 36, compact, margin, art, blocks, model};
}

function grid(ctx, b, spacing, color) {
  for (let x = b.x + spacing; x < b.x + b.w; x += spacing) line(ctx, x, b.y, x, end(b), color);
  for (let y = b.y + spacing; y < end(b); y += spacing) line(ctx, b.x, y, b.x + b.w, y, color);
}

function imageBox(image, b, maxScale = Infinity) {
  if (!image) return null;
  const w = image.naturalWidth, h = image.naturalHeight;
  if (!w || !h) return null;
  const scale = Math.min(b.w / w, b.h / h, maxScale);
  return box(b.x + (b.w - w * scale) / 2, b.y + (b.h - h * scale) / 2, w * scale, h * scale);
}

function contain(ctx, image, bounds) {
  const b = imageBox(image, bounds);
  if (!b) return false;
  ctx.drawImage(image, b.x, b.y, b.w, b.h);
  return true;
}

function cover(ctx, image, b, focusX = .5, focusY = .5) {
  if (!image?.naturalWidth || !image.naturalHeight) return false;
  const scale = Math.max(b.w / image.naturalWidth, b.h / image.naturalHeight);
  const w = b.w / scale, h = b.h / scale;
  ctx.drawImage(image, (image.naturalWidth - w) * focusX, (image.naturalHeight - h) * focusY, w, h, b.x, b.y, b.w, b.h);
  return true;
}

// Geometric marks for empty or unavailable item icons. They do not require a font.
function glyph(ctx, type, x, y, size, color) {
  const marks = {
    basic: [[6, 19], [17, 8], [17, 4], [21, 3], [20, 8], [9, 20], [6, 19]],
    battle: [[4, 14], [13, 4], [12, 11], [20, 10], [10, 21], [11, 14], [4, 14]],
    combo: [[3, 13], [9, 7], [14, 12], [21, 5], [17, 16], [10, 13], [5, 21], [3, 13]],
    ultimate: [[12, 2], [15, 9], [22, 12], [15, 15], [12, 22], [9, 15], [2, 12], [9, 9], [12, 2]],
    health: [[10, 4], [14, 4], [14, 10], [20, 10], [20, 14], [14, 14], [14, 20], [10, 20], [10, 14], [4, 14], [4, 10], [10, 10], [10, 4]],
    gear: [[12, 3], [20, 7], [20, 16], [12, 21], [4, 16], [4, 7], [12, 3]],
    operator: [[7, 20], [7, 16], [12, 13], [17, 16], [17, 20], [7, 20]],
  };
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(size / 24, size / 24);
  ctx.lineWidth = 1.4;
  ctx.lineJoin = 'round';
  polygon(ctx, marks[type] || marks.basic, null, color);
  if (type === 'operator') {
    ctx.beginPath();
    ctx.arc(12, 8, 4, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

function emblem(ctx, x, y) {
  polygon(ctx, [[x, y], [x + 30, y], [x + 30, y + 24], [x + 24, y + 30], [x, y + 30]], SIGNAL);
  polygon(ctx, [[x + 5, y + 8], [x + 25, y + 8], [x + 22, y + 11], [x + 8, y + 11]], '#171912');
  rect(ctx, x + 9, y + 13, 4, 10, '#171912');
  rect(ctx, x + 16, y + 13, 4, 10, '#171912');
}

function rail(ctx, x, y, width, height, color) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, width, height);
  ctx.clip();
  for (let i = -height; i < width; i += 15) polygon(ctx, [
    [x + i, y + height], [x + i + 6, y + height], [x + i + height + 6, y], [x + i + height, y],
  ], color);
  ctx.restore();
}

function artPanel(ctx, scene, asset, hit) {
  const b = scene.art, {x, y, w, h} = b;
  const {model: m, compact} = scene;
  const base = gradient(ctx, x, y, x + w, end(b), [[0, '#24272b'], [0.48, m.accent + '2e'], [1, '#111316']]);
  cut(ctx, b, 15, base, '#4b5058');
  ctx.save();
  ctx.clip();
  grid(ctx, b, compact ? 33 : 30, '#ffffff0e');
  const axis = x + (compact ? w * .72 : w * .51), cy = y + h * (compact ? .47 : .43);
  for (const r of [69, 101, 136]) {
    ctx.strokeStyle = m.accent + (r === 101 ? '58' : '2c');
    ctx.beginPath();
    ctx.arc(axis, cy, r, -.7, 5.25);
    ctx.stroke();
  }
  line(ctx, axis - 157, cy, axis + 153, cy, m.accent + '32');
  line(ctx, axis, y + 16, axis, end(b) - 38, m.accent + '32');
  polygon(ctx, [[axis - 130, y + 43], [axis + 83, y + 18], [axis + 111, y + 82],
    [axis + 69, end(b) - 60], [axis - 103, end(b) - 36]], m.accent + '13', m.accent + '35');
  const media = compact ? box(axis - 155, y + 8, 288, h - 13) :
    box(x + 34, y + 22, w - 106, Math.max(176, h - 115));
  const image = asset(m.art), photo = imageBox(image, media, compact ? 1.38 : 1.7);
  if (photo) {
    const {x: px, y: py, w: pw, h: ph} = photo, bevel = 17;
    ctx.save();
    cut(ctx, photo, bevel, null);
    ctx.clip();
    ctx.drawImage(image, px, py, pw, ph);
    const edge = gradient(ctx, px, py, px + pw, py,
      [[0, '#1a1d258c'], [.14, '#1a1d2500'], [.83, '#1a1d2500'], [1, '#1a1d259c']]);
    rect(ctx, px, py, pw, ph, edge);
    ctx.restore();
    // Edge brackets instead of a solid picture border.
    line(ctx, px + 1, py + 1, px + 34, py + 1, m.accent + '92', 2);
    line(ctx, px + 1, py + 1, px + 1, py + 27, m.accent + '92', 2);
    line(ctx, px + pw - 1, py + 27, px + pw - 1, py + bevel, m.accent + '92', 2);
    line(ctx, px + pw - 1, py + bevel, px + pw - bevel, py + 1, m.accent + '92', 2);
  } else {
    glyph(ctx, 'operator', axis - 46, cy - 42, 92, m.accent + '76');
  }
  const fog = compact ?
    gradient(ctx, x, y, x + w * .80, y, [[0, '#101214'], [.55, '#101214d9'], [1, '#10121400']]) :
    gradient(ctx, x, end(b) - 190, x, end(b), [[0, '#10121400'], [.57, '#101214e8'], [1, '#101214']]);
  rect(ctx, x, y, w, h, fog);
  if (compact) rect(ctx, x, end(b) - 6, w, 6, '#10121480');
  rail(ctx, x + 15, y + 17, 24, 4, m.accent + 'b0');
  const identY = compact ? end(b) - (m.owner ? 96 : 75) : end(b) - (m.owner ? 86 : 62);
  const identWidth = compact ? w * .60 : w - 37;
  const labelWidth = compact ? w * .55 : w - 37;
  const tx = x + 19;
  fit(ctx, m.element + ' / ' + m.role, tx, identY - 50, labelWidth, compact ? 19 : 17,
    {color: m.accent, mono: true, weight: 850, min: 15});
  fit(ctx, m.operator, tx, identY, identWidth, compact ? 53 : 49, {weight: 900, min: compact ? 37 : 33});
  fit(ctx, m.rarity + '★', tx, identY + 32, 72, 24, {color: SIGNAL, mono: true, weight: 850});
  fit(ctx, m.level, tx + 65, identY + 32, labelWidth - 65, 22, {color: INK, mono: true, weight: 750, min: 17});
  if (m.owner) fit(ctx, m.owner, tx, identY + 62, identWidth, compact ? 20 : 17, {color: MUTED, weight: 600});

  // The potential rail keeps all five ranks anchored to the same vertical line.
  const rx = x + w - 27, first = y + 59, step = compact ? 37 : Math.min(39, (h - 136) / 4);
  const size = compact ? 14 : 13;
  rect(ctx, rx - 23, y + 21, 46, first + step * 4 + 19 - (y + 21), '#111317d5');
  line(ctx, rx, first - 16, rx, first + step * 4 + 14, '#6d7480', 1);
  fit(ctx, 'P' + m.potential, rx, first - 22, 46, 15, {align: 'center', mono: true, color: SIGNAL});
  m.potentials.forEach((rank, i) => {
    const ry = first + step * i, active = i < m.potential;
    polygon(ctx, [[rx, ry - size], [rx + size, ry], [rx, ry + size], [rx - size, ry]],
      active ? SIGNAL : '#20252b', active ? SIGNAL : '#707981');
    fit(ctx, i + 1, rx, ry + 5, 16, 15, {align: 'center', mono: true, color: active ? '#16180f' : '#c4c9d0'});
    if (rank.detail) hit(box(rx - 20, ry - 17, 40, 34), rank);
  });
  rail(ctx, x + 15, end(b) - 6, 104, 4, SIGNAL);
  ctx.restore();
}

function section(ctx, b, title, accent) {
  if (!title) return;
  polygon(ctx, [[b.x, b.y - 20], [b.x + 7, b.y - 20], [b.x + 14, b.y - 10], [b.x + 7, b.y - 10]], accent);
  fit(ctx, title, b.x + 23, b.y - 7, b.w - 76, 18, {weight: 850, mono: true, color: '#d8dce1', min: 16});
  rail(ctx, b.x + b.w - 38, b.y - 15, 38, 4, '#858b93');
}

function drawWeapon(ctx, b, item, asset, accent, hit) {
  const {x, y, w, h} = b, atkWidth = item.attack ? 182 : 16;
  const fill = gradient(ctx, x, y, x + w, y, [[0, accent + '22'], [0.38, '#272b30'], [1, '#191d22']]);
  cut(ctx, b, 12, fill, '#424951');
  line(ctx, x + 1, y + 1, x + 1, y + h - 13, accent, 3);
  const icon = box(x + 13, y + 8, 97, h - 16);
  cut(ctx, icon, 10, '#111418', '#464c54');
  if (!contain(ctx, asset(item.icon), box(icon.x + 8, icon.y + 7, icon.w - 16, icon.h - 14))) {
    glyph(ctx, 'basic', icon.x + 27, icon.y + 14, 43, accent);
  }
  fit(ctx, item.label, x + 123, y + 36, w - 128 - atkWidth, 33, {weight: 850, min: 23});
  fit(ctx, item.meta, x + 124, y + 63, w - 128 - atkWidth, 19, {color: MUTED, mono: true, min: 16});
  if (item.attack) {
    line(ctx, x + w - atkWidth, y + 12, x + w - atkWidth, y + h - 12, '#535963');
    fit(ctx, item.attackLabel, x + w - 15, y + 26, atkWidth - 24, 17,
      {align: 'right', color: MUTED, min: 13, weight: 700});
    fit(ctx, item.attack, x + w - 15, y + 65, atkWidth - 24, 39, {align: 'right', color: INK, mono: true, min: 28});
  }
  hit(b, item);
}

function drawStat(ctx, b, item, accent, core) {
  const {x, y, w, h} = b;
  cut(ctx, b, core ? 9 : 5, core ? '#24272c' : '#191d22', '#353c45');
  if (core) {
    line(ctx, x + 2, y + 3, x + 2, end(b) - 10, accent, 3);
    glyph(ctx, item.key === 'baseHealth' ? 'health' : 'basic', x + w - 51, y + 23, 34, accent);
  } else if (item.main) {
    polygon(ctx, [[x + w - 16, y + 1], [x + w - 2, y + 1], [x + w - 2, y + 15]], accent);
  }
  fit(ctx, item.label, x + 13, y + (core ? 24 : 20), w - (core ? 67 : 21), core ? 19 : 17,
    {color: MUTED, min: 14});
  fit(ctx, item.value, x + 13, end(b) - (core ? 13 : 8), w - (core ? 67 : 21), core ? 40 : 26,
    {weight: 850, mono: true, color: core ? INK : item.main ? accent : INK, min: core ? 29 : 21});
}

function drawSkill(ctx, b, skill, asset, accent, compact, hit) {
  const {x, y, w} = b, ultimate = skill.id === 'ultimate', mark = ultimate ? SIGNAL : accent;
  cut(ctx, b, 9, ultimate ? '#303024' : '#20242a', ultimate ? '#766638' : '#3d444d');
  line(ctx, x + 1, y + 1, x + w - 9, y + 1, mark + (ultimate ? 'bb' : '75'));
  const small = 37;
  const icon = box(x + 10, y + 9, small, small);
  cut(ctx, icon, 5, '#101317', '#4a5159');
  if (!contain(ctx, asset(skill.icon), box(icon.x + 5, icon.y + 5, small - 10, small - 10))) {
    glyph(ctx, skill.id, icon.x + 6, icon.y + 6, small - 12, mark);
  }
  const metaW = Math.max(skill.rank.length * 11 + 16, 37);
  cut(ctx, box(x + w - metaW - 9, y + 10, metaW, 25), 4, ultimate ? SIGNAL : '#15191d', ultimate ? SIGNAL : '#4f5862');
  fit(ctx, skill.rank, x + w - metaW / 2 - 9, y + 28, metaW - 8, 17,
    {align: 'center', mono: true, color: ultimate ? '#16180f' : INK});
  if (compact) {
    fit(ctx, skill.label, x + 56, y + 33, w - metaW - 71, 22, {weight: 830, min: 17});
    fit(ctx, skill.meta, x + 12, y + 66, w - 23, 18, {color: MUTED, min: 15});
  } else {
    fit(ctx, skill.label, x + 11, y + 68, w - 22, 22, {weight: 830, min: 18});
    fit(ctx, skill.meta, x + 11, y + 89, w - 22, 16, {color: MUTED, min: 14});
  }
  if (skill.detail) hit(b, skill);
}

function drawAttachment(ctx, b, item, asset, accent, hit) {
  const {x, y, w, h} = b;
  cut(ctx, b, 8, '#1c2127', '#3e4650');
  if (!contain(ctx, asset(item.icon), box(x + 7, y + 5, 54, h - 10))) {
    glyph(ctx, item.kind, x + 16, y + 17, 29, accent);
  }
  line(ctx, x + 65, y + 10, x + 65, y + h - 10, '#434b55');
  fit(ctx, item.meta, x + 76, y + 22, w - 86, 16, {color: MUTED, mono: true, min: 14});
  fit(ctx, item.label, x + 76, y + 47, w - 86, 23, {min: 17, weight: 820});
  hit(b, item);
}

function drawTags(ctx, block, accent, hit, asset) {
  block.cells.forEach((b, i) => {
    const item = block.rows[i];
    cut(ctx, b, 5, '#1e2329', '#39424a');
    if (!item.icon || !asset || !contain(ctx, asset(item.icon), box(b.x + 6, b.y + 6, 21, 23)))
      polygon(ctx, [[b.x + 10, b.y + 18], [b.x + 15, b.y + 13], [b.x + 20, b.y + 18], [b.x + 15, b.y + 23]], accent);
    fit(ctx, item.label, b.x + 30, b.y + 23, b.w - 40, 18, {min: 14, weight: 740});
    if (item.detail) hit(b, item);
  });
}

export function layoutSquad(area, members, compact) {
  const gap = 12, columns = compact ? 1 : Math.min(3, members.length);
  if (!columns) return {b: area, cards: []};
  const w = (area.w - (columns - 1) * gap) / columns;
  const cards = [];
  let y = area.y, bottom = y;
  for (const [i, member] of members.entries()) {
    if (i && i % columns === 0) y = bottom + gap;
    const x = area.x + i % columns * (w + gap), inner = box(x + 12, y + 100, w - 24, 0);
    let cursor = inner.y;
    const sections = [];
    const add = (kind, rows, cols, h, gutter = 6) => {
      if (!rows?.length) return;
      const b = box(inner.x, cursor, inner.w, gridHeight(rows.length, cols, h, gutter));
      sections.push({kind, rows, cells: cells(b, rows.length, cols, h, gutter)});
      cursor = end(b) + 7;
    };
    const m = member.unit;
    if (m) {
      if (m.weapon) add('weapon', [m.weapon], 1, 55);
      add('traits', m.traits, 1, 23, 3);
      add('stats', [...m.core, ...m.attributes], 3, 37);
      add('skills', m.skills, 4, 40);
      add('talents', m.talents, 1, 23, 3);
      add('gear', m.gear, 2, 48);
      add('sets', m.sets, 1, 23, 3);
    }
    const b = box(x, y, w, cursor - y + (sections.length ? 5 : 0));
    cards.push({b, sections, member, number: i + 2});
    bottom = Math.max(bottom, end(b));
  }
  return {b: {...area, h: bottom - area.y}, cards};
}

export function drawSquad(ctx, squad, asset, hit) {
  for (const {b, sections, member, number} of squad.cards) {
    const {x, y, w} = b, m = member.unit || member, accent = m.elementColor;
    cut(ctx, b, 12, '#1a1e23', '#404750');
    const head = box(x + 1, y + 1, w - 2, 89);
    ctx.save();
    cut(ctx, head, 12, gradient(ctx, x, y, x + w, y + 55, [[0, '#20242a'], [1, accent + '4c']]));
    ctx.clip();
    const wide = asset(m.wide);
    if (wide) contain(ctx, wide, box(x + w * .22, y - 18, w * .83, 118));
    else contain(ctx, asset(m.icon), box(x + w - 73, y - 2, 64, 94));
    rect(ctx, x, y, w, 90, gradient(ctx, x, y, x + w, y, [[0, '#101317'], [.43, '#101317e6'], [.83, '#10131727'], [1, '#1013170d']]));
    line(ctx, x + 1, y + 89, x + w, y + 89, accent + '69');
    ctx.restore();
    fit(ctx, '0' + number, x + 12, y + 19, 26, 13, {color: SIGNAL, mono: true});
    gameIcon(ctx, asset, m.elementKey, box(x + 39, y + 6, 17, 17));
    fit(ctx, m.element, x + 61, y + 19, w - 115, 13, {color: accent, min: 11});
    fit(ctx, m.label, x + 12, y + 50, w - 86, 26, {weight: 875, min: 19});
    if (member.unit) {
      gameIcon(ctx, asset, 'elite' + m.promotion, box(x + 11, y + 60, 22, 22));
      fit(ctx, `LV. ${m.lv}  ·  E${m.promotion}  ·  P${m.potential}  ·  ${m.rarity}★`,
        x + 36, y + 77, w - 57, 15, {color: INK, mono: true, min: 13});
    } else fit(ctx, `${m.role}  ·  ${m.rarity}★`, x + 12, y + 76, w - 55, 15, {color: MUTED, min: 13});
    hit(head, member);

    for (const block of sections) block.cells.forEach((cell, i) => {
      const row = block.rows[i], {x, y, w, h} = cell;
      if (block.kind === 'stats') {
        rect(ctx, x, y, w, h, row.main ? accent + '20' : '#12161b');
        gameIcon(ctx, asset, row.key, box(x + 6, y + 9, 20, 20));
        fit(ctx, row.label, x + 32, y + 13, w - 38, 10, {color: MUTED, min: 9});
        fit(ctx, row.value, x + 32, y + 29, w - 38, 16, {color: row.main ? accent : INK, mono: true, min: 13});
        if (row.detail) hit(cell, row);
      } else if (block.kind === 'skills') {
        cut(ctx, cell, 5, row.id === 'ultimate' ? '#343021' : '#252b31', '#404850');
        const icon = box(x + 4, y + 6, 27, 27);
        if (!contain(ctx, asset(row.icon), icon)) glyph(ctx, row.id, icon.x, icon.y, icon.w, accent);
        fit(ctx, row.rank, x + w - 8, y + 26, w - 37, 17, {align: 'right', color: row.id === 'ultimate' ? SIGNAL : INK,
          mono: true, min: 14});
        hit(cell, row);
      } else if (block.kind === 'weapon' || block.kind === 'gear') {
        const weapon = block.kind === 'weapon', padding = weapon ? 56 : 42;
        const atkW = weapon && row.attack ? 66 : 4;
        cut(ctx, cell, 7, '#252b31', '#404850');
        const icon = box(x + 5, y + 5, padding - 12, h - 10);
        if (!contain(ctx, asset(row.icon), icon)) glyph(ctx, weapon ? 'basic' : 'gear', icon.x, icon.y, icon.w, accent);
        fit(ctx, row.label, x + padding, y + 22, w - padding - atkW - 5, weapon ? 21 : 16,
          {weight: 850, min: weapon ? 16 : 13});
        fit(ctx, weapon ? row.progress : row.meta, x + padding, end(cell) - 9, w - padding - atkW - 5, weapon ? 14 : 12,
          {color: MUTED, mono: true, min: 10});
        if (atkW > 4) {
          fit(ctx, row.attack, x + w - 9, y + 28, atkW - 12, 21, {color: accent, align: 'right', mono: true, min: 16});
          gameIcon(ctx, asset, 'baseAttack', box(x + w - 24, y + 34, 13, 13));
        }
        hit(cell, row);
      } else {
        rect(ctx, x, y, w, h, '#14181c');
        rect(ctx, x, y + 5, 2, h - 10, accent);
        const padding = row.icon && contain(ctx, asset(row.icon), box(x + 6, y + 3, 17, 17)) ? 28 : 9;
        fit(ctx, row.label, x + padding, y + 16, w - padding - 9, 14, {min: 12, color: MUTED});
        if (row.detail) hit(cell, row);
      }
    });
  }
}

export function drawCard(ctx, scene, asset, hit = () => {}) {
  const {width, height, margin, compact, model: m} = scene;
  ctx.textBaseline = 'alphabetic';
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  rect(ctx, 0, 0, width, height, '#111417');
  const light = gradient(ctx, 0, 10, width, height, [[0, '#272a2e'], [.43, '#181c21'], [1, '#101316']]);
  cut(ctx, box(1, 1, width - 2, height - 2), 18, light, '#535a61');
  grid(ctx, box(8, 51, width - 16, height - 94), compact ? 33 : 38, '#ffffff07');
  rect(ctx, 5, 5, width - 11, 47, '#0d0f11');
  line(ctx, 5, 52, width - 5, 52, '#545a63');
  emblem(ctx, margin, 13);
  fit(ctx, 'ENDFIELD / HUB', margin + 43, 36, 262, 26, {weight: 920, min: 22});
  if (!compact && m.title) fit(ctx, m.title, margin + 306, 34, width - 616, 22, {min: 18, color: MUTED});
  const endTab = compact ? 174 : 200;
  polygon(ctx, [[width - endTab - 21, 5], [width - 24, 5], [width - 6, 23], [width - 6, 51],
    [width - endTab, 51]], SIGNAL);
  fit(ctx, 'TALOS-II', width - endTab + 21, 35, endTab - 44, 24, {color: '#15160e', mono: true, weight: 900});
  rail(ctx, width - 36, 29, 18, 7, '#292719');
  artPanel(ctx, scene, asset, hit);
  for (const block of scene.blocks) {
    section(ctx, block.b, block.title, SIGNAL);
    if (['traits', 'sets', 'talents'].includes(block.kind)) {
      drawTags(ctx, block, m.accent, hit, asset);
    } else if (block.kind === 'squad') {
      drawSquad(ctx, block.squad, asset, hit);
    } else if (block.kind === 'notes') {
      cut(ctx, block.b, 7, '#1b2025', '#3d444c');
      block.lines.forEach((value, i) => fit(ctx, value, block.b.x + 15,
        block.b.y + 24 + i * (block.size + 6), block.b.w - 30, block.size, {color: MUTED, weight: 550}));
      hit(block.b, {label: m.labels.notes, detail: m.notes});
    } else {
      block.cells.forEach((b, i) => {
        const item = block.rows[i];
        if (block.kind === 'weapon') drawWeapon(ctx, b, item, asset, m.accent, hit);
        else if (block.kind === 'core' || block.kind === 'attributes') {
          drawStat(ctx, b, item, m.accent, block.kind === 'core');
          if (item.detail) hit(b, item);
        }
        else if (block.kind === 'skills') drawSkill(ctx, b, item, asset, m.accent, compact, hit);
        else drawAttachment(ctx, b, item, asset, m.accent, hit);
      });
    }
  }
  rect(ctx, margin, height - 35, width - margin * 2, 29, '#0f1215');
  line(ctx, margin, height - 35, width - margin, height - 35, '#424950');
  fit(ctx, compact && m.title ? m.title : m.code, margin + 8, height - 14, width - margin * 2 - 230, 16,
    {color: '#bdc3c9', mono: true, min: 14, weight: 760});
  fit(ctx, 'ENDFIELD  /  ' + m.version, width - margin - 63, height - 14, 214, 16,
    {color: MUTED, mono: true, align: 'right', min: 14});
  rail(ctx, width - margin - 44, height - 25, 36, 9, SIGNAL);
}

export {SIGNAL, INK, MUTED, box, cells, end, polygon, cut, line, rect, gradient, fit, noteLines,
  gridHeight, grid, contain, cover, glyph, emblem, rail, drawAttachment, drawTags};
