import {
  $, api, detail, route, view, e, t, local, name, num, qp, uri, thumb, image, entry,
  attr, star, chip, link, button, input, select, field, search, stats, stat, empty, notice,
  showError, debounce, options, range, symbol, busy, site,
} from './ui.mjs';

const kinds = ['operators', 'weapons', 'gear', 'items', 'enemies', 'recipes'];
const filterKeys = {
  operators: ['physical', 'heat', 'cryo', 'electric', 'nature'],
  weapons: ['sword', 'claym', 'lance', 'pistol', 'funnel'],
  gear: ['armor', 'gloves', 'kit'], items: ['material', 'food', 'achievement', 'factory'],
};
export const subtitle = row => [row.element, row.role, row.weapon_type, row.slot, row.category]
  .filter(Boolean).map(t).join(' · ');
const tabs = kind => `<nav class="tabs" aria-label="${e(t('wiki'))}">${kinds.map(k =>
  `<a class="button small" href="${site}/wiki/${k}" ${k === kind ? 'aria-current="page"' : ''}>${e(t(k))}</a>`).join('')}</nav>`;

export async function wiki() {
  const kind = route.kind || 'operators';
  if (route.id) return openEntry(kind, route.id);
  view.innerHTML = `${tabs(kind)}<form class="filters" id="wiki-filters">${search('q', 'search_entries')}
    ${filterKeys[kind] ? select('filter', '', [['', t('all')], ...options(filterKeys[kind])], `aria-label="${e(t('filter'))}"`) : ''}
    </form><div id="wiki-results"></div><div class="actions card-toolbar">${button('more', 'id="wiki-more" hidden')}</div>`;
  const form = $('#wiki-filters'), results = $('#wiki-results'), more = $('#wiki-more');
  let cursor = 0, controller;
  async function draw(reset = true) {
    controller?.abort();
    const current = new AbortController();
    controller = current;
    if (reset) {
      cursor = 0;
      results.innerHTML = empty('loading');
    }
    more.hidden = true;
    try {
      const query = qp({...Object.fromEntries(new FormData(form)), offset: cursor, limit: 48});
      const data = await api(`/catalog/${kind}?${query}`, {signal: current.signal});
      if (controller !== current) return;
      if (reset) results.innerHTML = '<div class="catalog-grid"></div>';
      $('.catalog-grid', results).insertAdjacentHTML('beforeend',
        data.items.map(row => entry(row, subtitle(row), uri(kind, row.id))).join('') || empty('no_results'));
      cursor += data.items.length;
      more.hidden = cursor >= data.total;
    } catch (error) { if (error.name !== 'AbortError') showError(error, results, draw); }
  }
  form.onsubmit = ev => { ev.preventDefault(); draw(); };
  form.addEventListener('input', debounce(draw));
  more.onclick = () => draw(false);
  await draw();
}

export function rankLabel(value) {
  return value <= 9 ? String(value) : 'M' + (value - 9);
}
export function operatorStats(operator, level) {
  const curve = operator.base_curve, i = Number(level) - 1;
  if (curve && i >= 0 && i < curve.attack.length) return {
    ...Object.fromEntries(Object.entries(curve.attributes)
      .map(([key, [base, growth]]) => [key, Math.round((base + growth * i) * 10000) / 10000])),
    baseAttack: curve.attack[i], baseHealth: curve.health[i],
  };
  return operator.level_stats[level] || {};
}
export function traitDescription(trait, rank) {
  const values = trait?.values || [];
  const row = Array.isArray(values[rank - 1]) ? values[rank - 1] : [values[rank - 1]];
  return local(trait?.description).replace(/\{(\d+)\}/g, (orig, i) =>
    row[Number(i)] == null ? orig : num(row[Number(i)]));
}
export const gearStats = item => `<ul class="stat-list"><li><span>${e(t('defense'))}</span><b>${num(item.defense)}</b></li>
  ${item.stats.map(s => `<li><span>${e(name(s))}</span><b>${s.value > 0 ? '+' : ''}${num(s.value)}${s.percent ? '%' : ''}</b></li>`).join('')}</ul>`;

function skillMarkup(skill, i) {
  return `<details class="skill-details" ${i === 0 ? 'open' : ''}>
    <summary>${thumb(skill)}<span>${e(name(skill))} <small class="muted">· ${e(t(skill.id))}</small></span></summary>
    <div><p>${e(local(skill.description))}</p>
      ${skill.scaling?.length ? field('level', select('rank', 1, range(1, skill.max_level).map(v => [v, rankLabel(v)]),
      `data-skill="${e(skill.id)}"`)) + '<div class="scaling"></div>' : ''}
    </div></details>`;
}
function descriptionList(rows, prefix = '') {
  return rows?.map((item, i) => `<details class="skill-details"><summary>${prefix ? `<span class="chip">${prefix}${i + 1}</span>` : ''}
    ${e(name(item))}</summary><div><p>${e(local(item.description))}</p></div></details>`).join('') || empty();
}

async function openEntry(kind, id) {
  const row = await detail(kind, id);
  const set = row.set_id ? await detail('sets', row.set_id).catch(() => null) : null;
  document.title = name(row) + ' · Endfield Hub';
  view.innerHTML = `${tabs(kind)}<article class="panel detail-hero" ${attr(row)}>
    ${image(row.art || row.icon) || thumb(row)}
    <div><div class="eyebrow">${e(t(kind))} / ${e(row.id)}</div><h2>${e(name(row))}</h2>
      <div class="chips">${star(row.rarity)}${[row.element, row.role, row.weapon_type, row.slot, row.category].filter(Boolean).map(k => chip(t(k), k === row.element ? 'element' : '')).join('')}</div>
      ${kind === 'operators' ? `<div class="actions card-toolbar">${link('new_build', site + '/builder/' + encodeURIComponent(id), 'primary', 'builder')}</div>` : ''}
    </div></article>`;
  let main = '', aside = '';
  if (kind === 'operators') {
    main = `<section class="panel"><h2>${e(t('skills'))}</h2>${row.skills.map(skillMarkup).join('')}</section>
      <section class="panel"><h2>${e(t('talents'))}</h2>${descriptionList(row.talents)}</section>
      <section class="panel"><h2>${e(t('potential'))}</h2>${descriptionList(row.potentials, 'P')}</section>`;
    aside = `<section class="panel"><h2>${e(t('stats'))}</h2>
      <ul class="stat-list"><li><span>${e(t('main_attribute'))}</span><b>${e(t(row.main_attribute))}</b></li>
      <li><span>${e(t('secondary_attribute'))}</span><b>${e(t(row.secondary_attribute))}</b></li></ul>
      ${field('level', select('node', 90, range(1, row.max_level).map(v => [v, v])))}
      <div id="op-stats" class="card-toolbar">${stats(operatorStats(row, 90))}</div><p>${e(t('stat_note'))}</p></section>`;
  } else if (kind === 'weapons') {
    main = `<section class="panel"><h2>${e(t('essence'))}</h2>${row.essence.length ?
      row.essence.map((s, i) => `<article class="skill-details"><div><h3>${e(name(s))}</h3>
        ${field('level', select('trait', 1, range(1, s.values.length).map(v => [v, v]), `data-trait="${i}"`))}
        <p>${e(traitDescription(s, 1))}</p></div></article>`).join('') : empty()}</section>`;
  } else if (kind === 'gear') {
    main = `<section class="panel"><h2>${e(t('stats'))}</h2><div class="chips">${chip(t('min_level') + ' ' + row.min_level)}${chip(row.tier)}</div>
      ${gearStats(row)}</section>`;
    if (set) aside = `<section class="panel"><h2>${e(t('set_bonus'))}</h2><h3>${e(name(set))}</h3><p>${e(local(set.description))}</p></section>`;
  } else if (kind === 'recipes') {
    const keys = [...new Set([...Object.keys(row.inputs), ...Object.keys(row.outputs)])];
    const items = await Promise.all(keys.map(key => detail('items', key)));
    const amounts = object => Object.entries(object).map(([key, qty]) =>
      `<li><a href="${uri('items', key)}">${e(name(items.find(item => item.id === key)))}</a><b>×${num(qty)}</b></li>`).join('');
    main = `<section class="panel"><h2>${e(local(row.machine_name))}</h2><div class="chips">${chip(num(row.seconds) + ' ' + t('seconds'))}</div>
      <h3 class="card-toolbar">${e(t('feed'))}</h3><ul class="stat-list">${amounts(row.inputs)}</ul>
      <h3>${e(t('factory_product'))}</h3><ul class="stat-list">${amounts(row.outputs)}</ul>
      ${link('factory', `${site}/factory?${qp({item: Object.keys(row.outputs)[0], recipe: row.id})}`, 'primary', 'factory')}</section>`;
  } else {
    main = `<section class="panel"><h2>${e(t(kind))}</h2>${row.description ? `<p>${e(local(row.description))}</p>` : ''}
      <div class="chips">${chip(row.id)}</div>
      ${row.category === 'factory' ? `<div class="actions card-toolbar">${link('factory', `${site}/factory?${qp({item: row.id})}`, 'primary', 'factory')}</div>` : ''}
      </section>`;
  }
  const levelable = ['operators', 'weapons'].includes(kind);
  if (levelable) aside += `<section class="panel"><h2>${e(t('level_cost'))}</h2>
    <form id="level-plan"><div class="field-grid">${field('from_level', input('start', 1, `type="number" min="1" max="${row.max_level}" required`))}
    ${field('to_level', input('target', row.max_level, `type="number" min="1" max="${row.max_level}" required`))}</div>
    <div class="actions card-toolbar"><button class="button primary" type="submit">${e(t('calculate'))}</button></div></form>
    <div id="level-result" class="card-toolbar"></div></section>`;
  view.insertAdjacentHTML('beforeend', `<div class="detail-grid"><div>${main}</div><div>${aside}</div></div>`);
  if (kind === 'operators') {
    $('[name=node]').onchange = ev => { $('#op-stats').innerHTML = stats(operatorStats(row, ev.target.value)); };
    view.querySelectorAll('[data-skill]').forEach(control => {
      const skill = row.skills.find(s => s.id === control.dataset.skill);
      const target = $('.scaling', control.closest('details'));
      const draw = () => {
        const level = Number(control.value) - 1;
        target.innerHTML = `<ul class="stat-list">${skill.scaling.filter(x => x.values[level] != null).map(x =>
          `<li><span>${e(x.label)}</span><b>${e(x.values[level])}</b></li>`).join('')}</ul>`;
      };
      control.onchange = draw;
      draw();
    });
  }
  if (kind === 'weapons') view.querySelectorAll('[data-trait]').forEach(control => {
    control.onchange = () => {
      $('p', control.closest('article')).textContent = traitDescription(row.essence[Number(control.dataset.trait)], Number(control.value));
    };
  });
  if (levelable) {
    const form = $('#level-plan'), target = $('#level-result');
    form.onsubmit = ev => {
      ev.preventDefault();
      busy($('button', form), async () => {
        try {
          const plan = await api(`/materials/${kind}/${encodeURIComponent(id)}?${new URLSearchParams(new FormData(form))}`);
          target.innerHTML = `<div class="stats-grid">${stat('xp', plan.xp)}${stat('currency', plan.currency)}</div>
            ${Object.keys(plan.materials).length ? `<ul class="stat-list">${Object.entries(plan.materials).map(([id, qty]) =>
              `<li><a href="${uri('items', id)}">${e(name(plan.items[id]))}</a><b>×${num(qty)}</b></li>`).join('')}</ul>` : ''}
            ${!plan.promotion_costs_complete ? notice('promotion_partial') : ''}`;
        } catch (error) { showError(error, target); }
      });
    };
  }
}
