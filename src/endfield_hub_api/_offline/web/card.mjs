import {download, e, link, local, meta, modal, name, num, symbol, t, uri} from './ui.mjs';
import {rankLabel, traitDescription} from './wiki.mjs';
import {drawCard, layoutCard} from './card-scene.mjs?v=2';
import {drawExpedition, layoutExpedition} from './expedition-scene.mjs?v=2';
import {GAME_ATLAS} from './game-icons.mjs';
import {calculateLoadoutStats, PERCENT_STATS} from './loadout-stats.mjs?v=2';

const SLOTS = ['armor', 'gloves', 'kit1', 'kit2'];
const COLORS = {
  heat: '#ff8970', cryo: '#9de4f8', electric: '#d8bfff', nature: '#c3e87a',
  physical: '#e2d4ae', signal: '#ffdf52', glacier: '#91daf6', violet: '#c9a5ff',
};
const CORE = ['baseHealth', 'baseAttack'];
const ATTRIBUTES = ['strength', 'agility', 'intellect', 'will'];
const BREAKPOINT = 590;
const images = new Map();
const STAGES = [20, 40, 60, 80, 90];
const LEGACY = {
  talos: {layout: layoutCard, draw: drawCard},
  expedition: {layout: layoutExpedition, draw: drawExpedition},
};
let panorama, panoramaRequest, panoramaFailedAt = 0, panoramaError;

function loadPanorama() {
  if (panorama) return Promise.resolve(panorama);
  if (panoramaRequest) return panoramaRequest;
  if (Date.now() - panoramaFailedAt < 4000) return Promise.reject(panoramaError);
  const retry = panoramaFailedAt ? '&retry=' + panoramaFailedAt : '';
  panoramaRequest = import('./panorama-scene.mjs?v=6' + retry)
    .then(module => (panorama = module))
    .catch(error => {
      panoramaError = error;
      panoramaFailedAt = Date.now();
      throw error;
    }).finally(() => { panoramaRequest = null; });
  return panoramaRequest;
}

function identity(op, b) {
  return {
    id: op.id, label: name(op), href: uri('operators', op.id), kind: 'operator',
    art: op.art || op.icon, icon: op.icon, splash: op.splash, wide: op.wide,
    rarity: op.rarity, element: t(op.element), elementKey: op.element, role: t(op.role), roleKey: op.role,
    elementColor: COLORS[op.element] || COLORS.signal,
    meta: [t(op.element), op.rarity ? op.rarity + '★' : ''].filter(Boolean).join(' · '),
    ...(b && {lv: b.level, promotion: b.promotion, potential: b.potential,
      level: `LV. ${b.level}  /  E${b.promotion}`}),
  };
}

const READOUTS = [
  ['defense', 'defense', 'defense'],
  ['critical', 'criticalRate', 'stat_crit_rate'],
  ['critical', 'criticalDamage', 'stat_crit_dmg'],
  ['healing', 'healingReceived', 'stat_heal_received'],
  ['energy', 'ultimateGain', 'stat_ultimate_gain'],
  [null, 'elementBonus', 'stat_element_bonus'],
  ['arts', 'artsIntensity', 'stat_intensity', true],
  ['healing', 'treatmentEfficiency', 'stat_treatment', true],
  ['comboDmg', 'damageCombo', 'stat_combo_dmg', true],
  ['battleDmg', 'damageBattle', 'stat_battle_dmg', true],
  ['ultimateDmg', 'damageUltimate', 'stat_ultimate_dmg', true],
  ['basicDmg', 'damageBasic', 'stat_basic_dmg', true],
  ['battleDmg', 'damageSkill', 'stat_skill_dmg', true],
];
const ELEMENT_STATS = {
  physical: 'damagePhysical', heat: 'damageHeat', electric: 'damageElectric',
  cryo: 'damageCryo', nature: 'damageNature',
};

const sourceKey = (operator, source, ref = '') => [operator, source, ref].join(':');
const gearKey = (operator, slot, part) => sourceKey(operator, 'gear-line', slot + ':' + part);

function statLinks(card, terms, stat) {
  const key = (source, ref) => sourceKey(card.operator.id, source, ref);
  const links = new Set(), seen = new Set();
  function visit(stat) {
    if (seen.has(stat)) return;
    seen.add(stat);
    for (const {source, ref, gear_part: part} of terms[stat] || []) {
      if (source === 'operator') continue;
      if (source === 'attribute') {
        links.add(key('stat', ref));
        visit(ref);
      } else if (source === 'trait') {
        links.add(key('trait', ref));
        links.add(key('weapon'));
      } else if (source === 'node') {
        links.add(key('node'));
      } else {
        links.add(key(source, ref));
        if (source === 'gear' && part != null) links.add(gearKey(card.operator.id, ref, part));
        if (source === 'set') {
          for (const [slot, item] of Object.entries(card.gear))
            if (item?.set_id === ref) links.add(key('gear', slot));
        }
      }
    }
  }
  visit(stat);
  links.delete(key('stat', stat));
  return [...links];
}

function statRows(card, effective, spec) {
  const {operator: op, weapon, gear} = card;
  const sources = {
    operator: () => t('stat_operator_base'),
    weapon: () => name(weapon),
    trait: i => name(weapon?.essence[i]) + ' · ' + t('weapon'),
    gear: slot => gear[slot] ? name(gear[slot]) : t(slot),
    set: id => name(card.set_bonuses?.find(item => item.id === id)),
    node: () => t('talent_attributes'),
    talent: id => name(op.combat_talents.flatMap(group => group.ranks).find(row => row.id === id)),
    potential: rank => t('potential') + ' P' + rank,
    attribute: key => t('stat_attribute_term', {stat: t(key)}),
  };
  return spec.flatMap(([key, stat, label, optional, element = op.element]) => {
    const numeric = effective.values[stat];
    if (!Number.isFinite(numeric) || (optional && !numeric)) return [];
    const format = v => num(v) + (PERCENT_STATS.has(stat) ? '%' : '');
    const value = format(numeric), before = effective.baseline[stat];
    const delta = Math.round((numeric - before) * 1e6) / 1e6;
    const bonus = delta ? (delta > 0 ? '+' : '') + format(delta) : '';
    const contributions = [...(effective.terms[stat] || [])];
    contributions.sort((a, b) => Number(b.source === 'operator') - Number(a.source === 'operator'));
    const detail = [t('stat_total') + ': ' + value, t('stat_before') + ': ' + format(before), '',
      ...contributions.map(term => {
        const caption = sources[term.source]?.(term.ref) || t('build_stats');
        const prefix = term.source === 'operator' || term.value < 0 ? '' : '+';
        return caption + ': ' + prefix + num(term.value) + (term.percent ? '%' : '');
      })].join('\n').trim();
    return [{key: key || op.element, iconKey: key || op.element, stat, kind: 'stat', numeric,
      label: t(label, {element: t(element)}), value, bonus, detail, main: stat === op.main_attribute,
      sourceKey: sourceKey(op.id, 'stat', stat), links: statLinks(card, effective.terms, stat),
      secondary: stat === op.secondary_attribute}];
  });
}

function loadoutModel(card) {
  const {build: b, operator: op, weapon, gear} = card;
  const source = (kind, ref) => sourceKey(op.id, kind, ref);
  const attack = card.weapon_level_stats?.baseAttack;
  const values = card.operator_level_stats || {};
  const baseStats = keys => keys.filter(key => Number.isFinite(values[key])).map(key => ({
    key, label: t(key), value: num(values[key]), main: key === op.main_attribute,
  }));
  const effective = card.loadout_stats || calculateLoadoutStats(card);
  const offElement = Object.entries(ELEMENT_STATS).flatMap(([element, stat]) =>
    element !== op.element && effective?.terms[stat]?.some(term => term.source === 'gear') ?
      [[element, stat, 'stat_element_bonus', true, element]] : []);
  const ranks = effective?.weapon_ranks || b.essence || [];
  const breakthrough = weapon && (b.weapon_breakthrough ?? STAGES.findIndex(cap => b.weapon_level <= cap));
  const talents = (op.combat_talents || []).flatMap(talent => {
    const row = talent.ranks[(b.talents?.[talent.id] || 0) - 1];
    return row ? [{label: name(row) + ' · ' + row.rank, rank: row.rank,
      icon: talent.icon, detail: local(row.description), sourceKey: source('talent', row.id)}] : [];
  });
  const extra = Object.entries(card.talent_attribute_bonuses || {}).map(([key, value]) => t(key) + ' +' + num(value));
  if (extra.length) talents.push({label: extra.join(' · '), detail: extra.join('\n'), sourceKey: source('node')});
  return {
    ...identity(op, b), operator: name(op),
    core: effective ? statRows(card, effective, [['baseHealth', 'health', 'stat_hp'], ['baseAttack', 'attack', 'stat_atk']]) : baseStats(CORE),
    attributes: effective ? statRows(card, effective, ATTRIBUTES.map(key => [key, key, key])) : baseStats(ATTRIBUTES),
    readouts: effective ? statRows(card, effective, [...READOUTS, ...offElement]) : [],
    ranks, talents,
    potentials: Array.from({length: 5}, (_, i) => {
      const item = op.potentials?.[i];
      return {
        label: `P${i + 1}${item ? ' · ' + name(item) : ''}`,
        detail: local(item?.description), sourceKey: source('potential', i + 1),
      };
    }),
    weapon: weapon && {
      label: name(weapon), icon: weapon.icon, href: uri('weapons', weapon.id), sourceKey: source('weapon'),
      meta: `${weapon.rarity}★  /  LV. ${b.weapon_level}  /  P${b.weapon_potential}${b.weapon_breakthrough == null ? '' : '  /  B' + breakthrough}  /  ${t(weapon.weapon_type)}`,
      progress: `${weapon.rarity}★  /  LV. ${b.weapon_level}  /  B${breakthrough}  /  P${b.weapon_potential}`,
      type: t(weapon.weapon_type),
      detail: [`${t('weapon_breakthrough')}: B${breakthrough}`, `${t('weapon_potential')}: P${b.weapon_potential}`,
        ...weapon.essence.flatMap((trait, i) => ranks[i] ?
          [name(trait) + ' ' + ranks[i] + ': ' + traitDescription(trait, ranks[i])] : [])].join('\n'),
      attack: Number.isFinite(attack) ? num(attack) : '', attackLabel: t('weapon_attack'),
    },
    traits: (weapon?.essence || []).flatMap((trait, i) => {
      const rank = ranks[i];
      return rank ? [{label: name(trait) + ' ' + rank, rank,
        index: i, short: name(trait), detail: traitDescription(trait, rank), sourceKey: source('trait', i)}] : [];
    }),
    skills: (op.skills || []).map(skill => {
      const rank = b.skills?.[skill.id] || 1, value = skill.scaling?.[0]?.values?.[rank - 1];
      return {
        id: skill.id, icon: skill.icon, label: name(skill), rank: String(rankLabel(rank)),
        level: rank, maxLevel: skill.max_level,
        meta: [t(skill.id), value].filter(Boolean).join(' · '), detail: local(skill.description),
      };
    }),
    gear: SLOTS.filter(slot => gear[slot]).map(slot => {
      const item = gear[slot], href = uri('gear', item.id), label = name(item);
      const rows = item.stats || [], ranks = rows.map(s => s.artificing || 0);
      const upgrade = ranks.some(Boolean) ? '+' + ranks.join('/') : '';
      const sign = (value, percent = false) => (value > 0 ? '+' : '') + num(value) + (percent ? '%' : '');
      const line = (part, title, value, rank = 0) => ({
        kind: 'gear-line', sourceKey: gearKey(op.id, slot, part), label: title, value, href, meta: t(slot),
        detail: `${label}\n${title}: ${value}${rank ? ' (+' + rank + ')' : ''}`,
      });
      const defense = Number.isFinite(item.defense) ? line('defense', t('defense'), sign(item.defense)) : null;
      const modifiers = rows.map((s, i) => line(i, name(s), sign(s.effective_value ?? s.value, s.percent), ranks[i]));
      return {
        label, icon: item.icon, kind: 'gear', href, upgrade, defense, modifiers,
        sourceKey: source('gear', slot),
        detail: [defense, ...modifiers].filter(Boolean).map(row => `${row.label}: ${row.value}`).join('\n'),
        meta: [t(slot), item.rarity ? item.rarity + '★' : '', upgrade].filter(Boolean).join(' · '),
      };
    }),
    sets: (card.set_bonuses || []).map(set => ({
      label: name(set) + ' ×' + set.pieces, detail: local(set.description), sourceKey: source('set', set.id),
    })),
  };
}

const loadoutAssets = m => [m.weapon?.icon, ...m.skills.map(s => s.icon), ...m.gear.map(g => g.icon), ...m.talents.map(t => t.icon)];
function modelFor(card, player, template = card.build.template === 'expedition' ? 'expedition' : 'talos') {
  const {build: b, team, team_cards: members = {}} = card;
  const model = {
    ...loadoutModel(card), template, title: b.title, notes: b.notes, version: card.catalog_version || meta.version,
    code: 'EF / ' + (b.operator_id.match(/\d+/)?.[0] || b.operator_id),
    owner: [player?.nickname, player?.uid ? 'UID ' + player.uid : ''].filter(Boolean).join(' · '),
    accent: COLORS[b.accent === 'element' ? card.operator.element : b.accent] || COLORS.signal,
    labels: {...Object.fromEntries(['weapon', 'skills', 'gear', 'team', 'notes', 'talents'].map(key => [key, t(key)])),
      stats: t('build_stats')},
    team: (team || []).filter(Boolean).map(op => ({
      ...identity(op), unit: members[op.id] && loadoutModel(members[op.id]),
    })),
  };
  model.assets = [...new Set([
    ...(template === 'expedition' ? [model.splash, model.wide, GAME_ATLAS] : []),
    model.art, ...loadoutAssets(model),
    ...model.team.flatMap(m => [
      m.icon, ...(template === 'expedition' || m.unit ? [m.wide, GAME_ATLAS] : []),
      ...(m.unit ? loadoutAssets(m.unit) : []),
    ]),
  ].filter(Boolean))];
  return model;
}

function artwork(url, retry = false) {
  if (!url?.startsWith('https://') && !url?.startsWith('/static/endfield/')) return null;
  const previous = images.get(url);
  if (previous && (previous.image || previous.pending || !retry && Date.now() - previous.failedAt < 15000)) return previous;
  const asset = {image: null, pending: true};
  asset.ready = new Promise(resolve => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.referrerPolicy = 'no-referrer';
    img.decoding = 'async';
    const finish = image => {
      clearTimeout(timer);
      img.onload = img.onerror = null;
      asset.image = image;
      asset.pending = false;
      if (!image) asset.failedAt = Date.now();
      resolve();
    };
    const timer = setTimeout(() => finish(null), url.includes('/characterportrait/') ? 8000 : 4500);
    img.onload = () => finish(img);
    img.onerror = () => finish(null);
    img.src = url;
  });
  if (images.size >= 160) images.delete(images.keys().next().value);
  images.set(url, asset);
  return asset;
}

const loaded = url => images.get(url)?.image;

function unitText(m) {
  return `<h2>${e(m.operator)}</h2><p>${e([m.title, m.element, m.role, m.level, m.rarity + '★',
    t('potential') + ': P' + m.potential, m.owner].filter(Boolean).join(' · '))}</p>
    ${m.weapon ? `<p>${e(m.weapon.label)} · ${e(m.weapon.meta)} ${m.weapon.attack ?
      `· ${e(m.weapon.attackLabel)}: ${e(m.weapon.attack)}` : ''}</p>` : ''}
    <dl>${[...m.core, ...m.attributes, ...m.readouts].map(row =>
      `<dt>${e(row.label)}</dt><dd>${e(row.value)}${row.bonus ? ' (' + e(row.bonus) + ')' : ''}</dd>`).join('')}</dl>
    ${m.skills.length ? `<ul>${m.skills.map(skill => `<li>${e(skill.label)} · ${e(skill.rank)} · ${e(skill.meta)}</li>`).join('')}</ul>` : ''}
    ${[...m.traits, ...m.talents, ...m.gear, ...m.sets].map(row => `<p>${e([row.label, row.meta, row.detail].filter(Boolean).join(' · '))}</p>`).join('')}`;
}

function textVersion(m) {
  return unitText(m) + (m.notes ? `<p>${e(m.notes)}</p>` : '') +
    (m.team.length ? `<section><h2>${e(m.labels.team)}</h2>${m.team.map(member => member.unit ?
      `<section>${unitText(member.unit)}</section>` : `<p>${e(member.label)} · ${e(member.meta)}</p>`).join('')}</section>` : '');
}

function placeTargets(layer, targets, scene) {
  const children = targets.map(({b, item}) => {
    const el = document.createElement(item.href && !item.detail ? 'a' : 'button');
    el.className = 'ef-card-target';
    if (item.kind === 'stat') el.dataset.efStat = item.stat;
    if (item.kind === 'skill') el.dataset.efSkill = item.id;
    if (item.kind === 'gear-line') el.dataset.efGearLine = '';
    if (item.sourceKey) el.dataset.efSource = item.sourceKey;
    el.setAttribute('aria-label', [item.label, item.value ?? item.rank, item.meta].filter(Boolean).join(' · '));
    el.style.left = b.x / scene.width * 100 + '%';
    el.style.top = b.y / scene.height * 100 + '%';
    el.style.width = b.w / scene.width * 100 + '%';
    el.style.height = b.h / scene.height * 100 + '%';
    if (el.tagName === 'A') el.href = item.href;
    else {
      el.type = 'button';
      el.setAttribute('aria-haspopup', 'dialog');
      el.onclick = () => modal(item.label, `<p class="ef-card-detail muted">${e(item.detail)}</p>
        ${item.href ? link('wiki', item.href, 'small') : ''}`);
    }
    return el;
  });
  layer.replaceChildren(...children);
  return new Map(targets.flatMap(({item}, i) => item.sourceKey ?
    [[children[i], {key: item.sourceKey, links: new Set(item.links)}]] : []));
}

function wireStatLinks(layer) {
  let nodes = new Map(), hovered = null, focused = null;
  const targetOf = el => el instanceof Element ? el.closest('[data-ef-source]') : null;
  function update() {
    const anchor = nodes.get(hovered || focused);
    for (const [el, item] of nodes) {
      el.classList.toggle('is-link-origin', item === anchor);
      el.classList.toggle('is-link-related', !!anchor && item !== anchor &&
        (anchor.links.has(item.key) || item.links.has(anchor.key)));
    }
  }
  layer.addEventListener('pointerover', ev => {
    hovered = targetOf(ev.target);
    update();
  });
  layer.addEventListener('pointerout', ev => {
    hovered = targetOf(ev.relatedTarget);
    update();
  });
  layer.addEventListener('focusin', ev => {
    focused = ev.target.matches(':focus-visible') ? targetOf(ev.target) : null;
    update();
  });
  layer.addEventListener('focusout', ev => {
    focused = targetOf(ev.relatedTarget);
    update();
  });
  return next => {
    nodes = next;
    hovered = layer.querySelector('[data-ef-source]:hover');
    focused = layer.querySelector('[data-ef-source]:focus-visible');
    update();
  };
}

export function mountCard(host) {
  const stage = document.createElement('article');
  stage.className = 'build-card ef-card-stage';
  stage.innerHTML = '<canvas class="ef-card-canvas" aria-hidden="true"></canvas><div class="ef-card-targets"></div><div class="ef-card-text"></div>';
  const status = document.createElement('p');
  status.className = 'ef-card-status muted';
  status.setAttribute('role', 'status');
  status.hidden = true;
  host.replaceChildren(stage, status);
  const canvas = stage.querySelector('canvas'), ctx = canvas.getContext('2d');
  const targets = stage.querySelector('.ef-card-targets'), text = stage.querySelector('.ef-card-text');
  const showLinks = wireStatLinks(targets);
  let surface = host, expanded, observer;
  let current, renderer, fallback, frame = 0, layoutWidth = 0, targetKey, ticket = 0;
  let paintedTemplate, previewMotion;
  const watched = new Set();
  const isCompact = () => surface.clientWidth < BREAKPOINT;

  function paint() {
    frame = 0;
    if (!current || !ctx || !host.isConnected) return;
    const width = surface.clientWidth;
    if (!width) return;
    layoutWidth = width;
    try {
      const scene = renderer.layout(ctx, current, isCompact());
      const density = Math.min(2.5, window.devicePixelRatio || 1);
      const pixels = Math.min(3840, Math.round(width * density));
      const height = Math.round(pixels * scene.height / scene.width);
      if (canvas.width !== pixels || canvas.height !== height || paintedTemplate !== current.template) {
        canvas.width = pixels;
        canvas.height = height;
      }
      ctx.setTransform(pixels / scene.width, 0, 0, height / scene.height, 0, 0);
      const hits = [];
      if (!renderer.createPreview) clearMotion();
      else previewMotion ||= renderer.createPreview(stage, canvas);
      const hit = (b, item) => hits.push({b, item});
      if (previewMotion) previewMotion.paint(ctx, scene, loaded, hit);
      else renderer.draw(ctx, scene, loaded, hit);
      canvas.style.aspectRatio = scene.width + ' / ' + scene.height;
      paintedTemplate = current.template;
      stage.dataset.template = paintedTemplate;
      stage.dataset.layout = scene.compact ? 'compact' : 'wide';
      stage.dataset.art = current.template !== 'talos' && (loaded(current.heroArt) || loaded(current.splash)) ? 'splash' :
        current.template !== 'talos' && loaded(current.wide) ? 'wide' : 'portrait';
      const key = JSON.stringify([scene.width, scene.height, hits]);
      if (key !== targetKey) {
        showLinks(placeTargets(targets, hits, scene));
        targetKey = key;
      }
      previewMotion?.afterTargets();
    } catch (error) {
      if (!fallback) throw error;
      paintedTemplate = undefined;
      showFallback(fallback, error);
    }
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(paint);
  }
  function clearMotion() {
    previewMotion?.destroy();
    previewMotion = null;
  }

  function watch(url, fallbackUrl) {
    const asset = artwork(url);
    if (!asset) return;
    if (!asset.pending) {
      if (fallbackUrl && !asset.image) watch(fallbackUrl);
      return;
    }
    if (watched.has(asset)) return;
    watched.add(asset);
    asset.ready.then(image => {
      watched.delete(asset);
      if (!current) return;
      if (fallbackUrl && current.heroArt === url && !image) watch(fallbackUrl);
      if (current.assets.includes(url) || (current.heroArt && current.splash === url)) schedule();
    });
  }

  function use(model, nextRenderer = LEGACY[model.template], fallbackModel = null) {
    current = model;
    stage.style.setProperty('--card-link', model.accent);
    renderer = nextRenderer;
    fallback = fallbackModel;
    text.innerHTML = textVersion(model);
    if (!ctx) { stage.dataset.template = model.template; return; }
    for (const url of model.assets) watch(url, url === model.heroArt ? model.splash : null);
    schedule();
  }

  function showFallback(base, error) {
    clearMotion();
    console.warn('Panorama preview is unavailable', error);
    stage.removeAttribute('aria-busy');
    status.textContent = t('panorama_unavailable');
    status.hidden = false;
    use(base);
  }
  if (ctx) {
    observer = new ResizeObserver(() => {
      if (surface.clientWidth !== layoutWidth) schedule();
    });
    observer.observe(host);
    stage.classList.add('has-canvas');
  } else canvas.hidden = true;

  function moveCard(to) {
    observer?.unobserve(surface);
    surface = to;
    surface.append(stage, status);
    observer?.observe(surface);
    schedule();
  }

  function expand() {
    if (!current && !text.hasChildNodes()) return;
    if (!expanded) {
      expanded = document.createElement('dialog');
      expanded.className = 'ef-card-expanded';
      expanded.setAttribute('aria-label', t('build'));
      expanded.innerHTML = `<header class="ef-expanded-head"><h2>${symbol('builds')} ${e(t('build'))}</h2>
        <button class="button" type="button" autofocus>${symbol('close')} ${e(t('close'))}</button></header>
        <div class="ef-expanded-body"></div>`;
      expanded.querySelector('button').onclick = () => expanded.close();
      expanded.addEventListener('close', () => {
        if (!expanded.open) moveCard(host);
      });
      document.body.append(expanded);
    }
    if (expanded.open) return;
    expanded.showModal();
    expanded.scrollTop = 0;
    moveCard(expanded.querySelector('.ef-expanded-body'));
  }

  return {
    expand,
    update(card, player) {
      const id = ++ticket;
      stage.dataset.accent = card.build.accent;
      stage.removeAttribute('aria-busy');
      status.hidden = true;
      if (card.build.template !== 'panorama') {
        use(modelFor(card, player));
        return;
      }
      const base = modelFor(card, player, 'expedition');
      const apply = module => {
        if (id !== ticket) return;
        stage.removeAttribute('aria-busy');
        use(module.panoramaModel(base, card), {
          layout: module.layoutPanorama, draw: module.drawPanorama, createPreview: module.createPanoramaPreview,
        }, base);
      };
      if (panorama) {
        try { apply(panorama); } catch (error) { showFallback(base, error); }
      } else {
        if (!current) text.innerHTML = textVersion(base);
        stage.setAttribute('aria-busy', 'true');
        loadPanorama().then(apply).catch(error => { if (id === ticket) showFallback(base, error); });
      }
    },
    isCompact,
  };
}

export async function renderCardPNG(card, player, compact = false, scale = 2) {
  const wantsPanorama = card.build.template === 'panorama';
  const module = wantsPanorama ? await loadPanorama() : null;
  const base = modelFor(card, player, wantsPanorama ? 'expedition' : undefined);
  const model = module ? module.panoramaModel(base, card) : base;
  const renderer = module ? {layout: module.layoutPanorama, draw: module.drawPanorama} : LEGACY[model.template];
  await Promise.all(model.assets.map(url => artwork(url, true)?.ready));
  if (model.heroArt && !loaded(model.heroArt)) await artwork(model.splash, true)?.ready;
  const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  const scene = renderer.layout(ctx, model, compact);
  canvas.width = scene.width * scale;
  canvas.height = scene.height * scale;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  renderer.draw(ctx, scene, loaded);
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('PNG encoding failed');
  return blob;
}

export async function exportCard(card, player, compact = false) {
  const blob = await renderCardPNG(card, player, compact);
  const {operator_id: id, template} = card.build;
  download(`endfield-${id}${template === 'talos' ? '' : '-' + template}.png`, blob);
}
