export const {ui, meta, locale} = JSON.parse(document.querySelector('#ef-config').textContent);
export const view = document.querySelector('#ef-view');
export const route = document.body.dataset;
export const $ = (s, root = document) => root.querySelector(s);
export const $$ = (s, root = document) => [...root.querySelectorAll(s)];
export const e = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
export const t = (key, variables = {}) => (ui[key] || key).replace(/\{(\w+)\}/g, (_, k) => variables[k] ?? '');
export const local = values => typeof values === 'string' ? values : values?.[locale] || values?.en || '';
export const name = item => local(item?.name) || item?.id || '—';
export const symbol = id => `<svg class="icon" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const formatting = new Intl.NumberFormat(locale, {maximumFractionDigits: 2});
export const num = value => formatting.format(value);
export const date = value => new Intl.DateTimeFormat(locale, {dateStyle: 'medium', timeStyle: 'short'}).format(new Date(value));
export const qp = values => new URLSearchParams(Object.entries(values).filter(([, v]) => v !== '' && v != null));
export const apiPath = '/api/endfield/v1';
export const site = '/endfield';
export const uri = (kind, id) => `${site}/wiki/${kind}/${encodeURIComponent(id)}`;
export const empty = (key = 'empty') => `<div class="empty">${e(t(key))}</div>`;
export const notice = (key, vars) => `<p class="notice">${e(t(key, vars))}</p>`;
export const star = v => v > 0 ? `<span class="stars" data-rarity="${Number(v)}">${Number(v)}★</span>` : '';
export const chip = (label, cls = '') => `<span class="chip ${cls}">${e(label)}</span>`;
export const attr = (item = {}) => `data-rarity="${Number(item.rarity) || 0}" data-element="${e(item.element || '')}"`;

export function image(url, cls = '', alt = '') {
  return url?.startsWith('https://') || url?.startsWith('/static/endfield/') ?
    `<img src="${e(url)}" class="${cls}" alt="${e(alt)}" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : '';
}
export const thumb = item => image(item?.icon, 'thumb') || `<span class="thumb placeholder" aria-hidden="true">${symbol('wiki')}</span>`;
export const entry = (item, subtitle = '', href = '') => {
  const contents = `${thumb(item)}<span><strong>${e(name(item))}</strong><small>${star(item.rarity)} ${e(subtitle)}</small></span>`;
  return href ? `<a class="entry" ${attr(item)} href="${e(href)}">${contents}</a>` :
    `<div class="entry" ${attr(item)}>${contents}</div>`;
};
export const heading = (label, sub = '') => `<div class="section-head"><div><h2>${e(t(label))}</h2>${sub ? `<p class="muted">${e(sub)}</p>` : ''}</div></div>`;
export const button = (label, data = '', cls = '', icon = '') =>
  `<button type="button" class="button ${cls}" ${data}>${icon ? symbol(icon) : ''}${e(t(label))}</button>`;
export const link = (label, href, cls = '', icon = '') =>
  `<a class="button ${cls}" href="${e(href)}">${icon ? symbol(icon) : ''}${e(t(label))}</a>`;
export const field = (label, html) => `<label class="field"><span>${e(t(label))}</span>${html}</label>`;
export const input = (key, value = '', settings = '') => `<input name="${e(key)}" value="${e(value)}" ${settings}>`;
export const select = (key, value, options, settings = '') => `<select name="${e(key)}" ${settings}>${options.map(([v, label]) =>
  `<option value="${e(v)}"${String(v) === String(value) ? ' selected' : ''}>${e(label)}</option>`).join('')}</select>`;
export const search = (key, label, value = '') => `<label class="searchbox">${symbol('search')}${input(key, value,
  `type="search" maxlength="120" aria-label="${e(t(label))}" placeholder="${e(t(label))}"`)}</label>`;
export const stat = (label, value) => `<div class="stat"><small>${e(t(label))}</small><b>${e(typeof value === 'number' ? num(value) : value)}</b></div>`;
export const range = (a, b) => Array.from({length: Math.max(0, b - a + 1)}, (_, i) => a + i);
export const stats = values => `<div class="stats-grid">${Object.entries(values).map(([key, value]) => stat(key, value)).join('')}</div>`;
export const options = keys => keys.map(k => [k, t(k)]);
export const emptyOption = label => ['', t(label)];

let auth = null, authRequest, pending, toastTimer;
const cache = new Map();
const dialog = $('#ef-dialog');
export class HTTPError extends Error {
  constructor(status, data) {
    super(ui[data?.error] ? t(data.error, {field: data.field || ''}) : t('failed'));
    this.status = status;
    this.data = data;
  }
}
export async function request(url, {method = 'GET', body, signal} = {}) {
  const response = await fetch(url, {method, signal, credentials: 'same-origin', headers: {
    Accept: 'application/json', ...(body === undefined ? {} : {'Content-Type': 'application/json'}),
    ...(method === 'GET' || !auth?.csrf ? {} : {'X-CSRF-Token': auth.csrf}),
  }, ...(body === undefined ? {} : {body: JSON.stringify(body)})});
  let result;
  try { result = await response.json(); } catch { throw new HTTPError(response.status); }
  if (!response.ok) throw new HTTPError(response.status, result);
  return result;
}
export const api = (path, options) => request(apiPath + path, options);
export function cached(path) {
  if (!cache.has(path)) cache.set(path, api(path).catch(err => { cache.delete(path); throw err; }));
  return cache.get(path);
}
export const index = kind => cached(`/catalog/${kind}?limit=500`).then(x => x.items);
export const detail = (kind, id) => id ? cached(`/catalog/${kind}/${encodeURIComponent(id)}`) : Promise.resolve(null);
export const byId = rows => new Map(rows.map(row => [row.id, row]));

export function toast(message, error = false) {
  const target = $('#ef-toast');
  const container = dialog.open ? dialog : document.body;
  if (target.parentNode !== container) container.append(target);
  target.classList.toggle('error', error);
  target.textContent = message;
  target.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { target.hidden = true; }, 4200);
}
export const fail = error => toast(error instanceof HTTPError ? error.message : t('failed'), true);
export function showError(error, target = view, retry = null) {
  const message = error instanceof HTTPError ? error.message : t('failed');
  target.innerHTML = `<div class="empty">${e(message)}${retry ? `<br>${button('reload', 'data-retry')}` : ''}</div>`;
  if (retry) $('[data-retry]', target).onclick = retry;
}
export async function busy(element, work) {
  if (element?.disabled) return;
  if (element) element.disabled = true;
  try { return await work(); }
  catch (error) { fail(error); }
  finally { if (element) element.disabled = false; }
}
export function modal(title, contents) {
  dialog.setAttribute('aria-labelledby', 'ef-modal-title');
  dialog.innerHTML = `<div class="dialog-head"><h2 id="ef-modal-title">${e(title)}</h2><button type="button" class="button small" data-close aria-label="${e(t('close'))}">${symbol('close')}</button></div>${contents}`;
  $('[data-close]', dialog).onclick = () => dialog.close();
  if (!dialog.open) dialog.showModal();
  return dialog;
}
export const closeModal = () => dialog.close();
dialog.addEventListener('click', ev => { if (ev.target === dialog) dialog.close(); });

export function picker(label, rows, selected, callback, {allowEmpty = true, caption = () => ''} = {}) {
  const box = modal(t(label), `${search('query', 'search_entries')}${allowEmpty ? button('remove', 'data-remove', 'small') : ''}<div class="picker-results"></div>`);
  const result = $('.picker-results', box), query = $('[name=query]', box);
  const choose = value => { closeModal(); callback(value); };
  const draw = () => {
    const q = query.value.toLocaleLowerCase().trim();
    const choices = rows.filter(row => !q || `${name(row)} ${row.id} ${caption(row)}`.toLocaleLowerCase().includes(q));
    result.innerHTML = choices.map(row => `<button type="button" class="entry" data-choice="${e(row.id)}" ${attr(row)}
      aria-pressed="${row.id === selected}">${thumb(row)}<span><strong>${e(name(row))}</strong><small>${star(row.rarity)} ${e(caption(row))}</small></span></button>`).join('') || empty('no_results');
  };
  result.onclick = ev => {
    const pick = ev.target.closest('[data-choice]');
    if (pick) choose(pick.dataset.choice);
  };
  query.addEventListener('input', draw);
  if (allowEmpty) $('[data-remove]', box).onclick = () => choose('');
  draw();
  query.focus();
}

function reflectAccount() {
  const target = $('#ef-account');
  const label = auth?.user ? t('profile') : t('sign_in');
  target.setAttribute('aria-label', label);
  target.title = label;
  $('span', target).textContent = auth?.user?.login || label;
}
export async function getAccount(force = false) {
  if (auth && !force) return auth.user;
  if (!authRequest || force) authRequest = request('/api/account/me').then(value => {
    auth = value;
    reflectAccount();
    return value.user;
  }).finally(() => { authRequest = null; });
  return authRequest;
}
export const who = () => auth?.user;
export async function logout() {
  auth = await request('/api/account/logout', {method: 'POST', body: {}});
  location.reload();
}
export function signIn(create = false, callback = null) {
  if (callback) pending = callback;
  const box = modal(t(create ? 'register' : 'sign_in'), `<form class="dialog-form">
    <p class="notice">${e(t('shared_auth'))}</p>${create ?
      field('email', input('email', '', 'type="email" autocomplete="email" required maxlength="254"')) +
      field('login', input('login', '', `autocomplete="username" required minlength="3" maxlength="32" placeholder="${e(t('login_hint'))}"`)) :
      field('identity', input('identity', '', 'autocomplete="username" required maxlength="254"'))}
    ${field('password', input('password', '', `type="password" required maxlength="256" autocomplete="${create ? 'new-password' : 'current-password'}" ${create ? 'minlength="10"' : ''}`))}
    <p role="alert" class="notice" hidden></p>
    <div class="actions"><button class="button primary" type="submit">${e(t(create ? 'register' : 'sign_in'))}</button>${button(create ? 'sign_in' : 'register', 'data-auth-switch')}</div>
    </form>`);
  $('[data-auth-switch]', box).onclick = () => signIn(!create);
  $('form', box).onsubmit = async ev => {
    ev.preventDefault();
    const form = ev.currentTarget, submit = $('button[type=submit]', form), error = $('[role=alert]', form);
    if (submit.disabled) return;
    submit.disabled = true;
    error.hidden = true;
    try {
      await getAccount();
      auth = await request('/api/account/' + (create ? 'register' : 'login'), {
        method: 'POST', body: Object.fromEntries(new FormData(form)),
      });
      reflectAccount();
      const task = pending;
      pending = null;
      closeModal();
      if (task) await task();
      else if (route.page === 'profile' || route.page === 'tracker') location.reload();
    } catch {
      if (dialog.open) {
        error.textContent = t(create ? 'register_error' : 'auth_error');
        error.hidden = false;
      } else fail();
    } finally { submit.disabled = false; }
  };
}
dialog.addEventListener('close', () => { if (!dialog.open) pending = null; });
export async function signed(action) {
  try {
    if (await getAccount()) return await action();
    return signIn(false, action);
  } catch (error) {
    if (error.status === 401) {
      auth = null;
      return signIn(false, action);
    }
    if (error.data?.error === 'csrf_expired') {
      await getAccount(true);
      return action();
    }
    throw error;
  }
}
export function mountChrome() {
  getAccount().catch(() => {});
  $('#ef-account').onclick = () => who() ? location.assign(site + '/profile') : signIn();
  $('#ef-lang').onchange = ev => {
    const url = new URL(location.href);
    url.searchParams.set('lang', ev.target.value);
    location.assign(url.href);
  };
  document.addEventListener('error', ev => {
    if (ev.target instanceof HTMLImageElement && ev.target.src.startsWith('https://')) {
      ev.target.classList.add('image-missing');
    }
  }, true);
}
export const debounce = (fn, ms = 200) => {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
};
export async function copy(url) {
  await navigator.clipboard.writeText(new URL(url, location.origin).href);
  toast(t('copied'));
}
export function download(filename, value, mime = 'application/json') {
  const blob = value instanceof Blob ? value : new Blob([JSON.stringify(value, null, 2) + '\n'], {type: mime});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function readJson(file, max = 4 * 1024 * 1024) {
  if (!file || file.size > max) throw new HTTPError(422, {error: 'invalid_history'});
  return JSON.parse(await file.text());
}
