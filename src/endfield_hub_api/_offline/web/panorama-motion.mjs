// Panorama only: animate the art on separate layers and repaint just the skills.
const layer = className => Object.assign(document.createElement('canvas'), {className});
const reduce = () => matchMedia('(prefers-reduced-motion: reduce)');

export function mountPanoramaMotion(stage, canvas, painters) {
  const back = layer('ef-panorama-background');
  const ghost = layer('ef-panorama-previous');
  const water = layer('ef-panorama-water');
  const backCtx = back.getContext('2d'), ghostCtx = ghost.getContext('2d'), waterCtx = water.getContext('2d');
  if (!backCtx || !ghostCtx || !waterCtx) return null;
  for (const node of [back, ghost, water]) node.setAttribute('aria-hidden', 'true');
  ghost.hidden = true;
  canvas.before(back, ghost);
  canvas.after(water);
  stage.classList.add('ef-panorama-motion');

  const motion = reduce();
  let scene, assets, bounds, art, fade, reveal, raf = 0, last = -Infinity, visible = true, hot = '';
  let previousStats, previousOperator;
  const allowed = () => !motion.matches && visible && !document.hidden && stage.isConnected;
  const stop = () => { if (raf) cancelAnimationFrame(raf); raf = 0; };
  function waterFrame(time) {
    if (!bounds) return;
    const {x, y, w, h} = bounds, sx = water.width / w, sy = water.height / h;
    waterCtx.setTransform(sx, 0, 0, sy, -x * sx, -y * sy);
    waterCtx.clearRect(x, y, w, h);
    waterCtx.imageSmoothingQuality = 'high';
    painters.skills(waterCtx, scene, assets, time, hot);
  }
  function tick(now) {
    raf = 0;
    if (!allowed() || !bounds) return;
    if (now - last >= 30) {
      waterFrame(now / 1000);
      last = now;
    }
    raf = requestAnimationFrame(tick);
  }
  function sync() {
    if (allowed() && bounds) {
      if (!raf) raf = requestAnimationFrame(tick);
    } else {
      stop();
      fade?.cancel();
      reveal?.cancel();
      ghost.hidden = true;
      if (motion.matches && bounds) waterFrame(0);
    }
  }
  const observer = 'IntersectionObserver' in window ? new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }) : null;
  observer?.observe(stage);
  motion.addEventListener?.('change', sync);
  document.addEventListener('visibilitychange', sync);
  const skillAt = node => node?.closest?.('[data-ef-skill]')?.dataset.efSkill || '';
  function active(event) {
    hot = event.type === 'pointerout' || event.type === 'focusout' ? skillAt(event.relatedTarget) : skillAt(event.target);
  }
  const focusEvents = ['pointerover', 'pointerout', 'focusin', 'focusout'];
  for (const event of focusEvents) stage.addEventListener(event, active);

  function prepareWater(next) {
    const slots = next.skills;
    if (!slots.length) { bounds = null; water.hidden = true; return; }
    const first = slots[0], tail = slots.at(-1);
    bounds = {x: first.x - 5, y: first.y - 5, w: tail.x + tail.w - first.x + 10, h: first.h + 9};
    const {x, y, w, h} = bounds;
    water.style.left = x / next.width * 100 + '%';
    water.style.top = y / next.height * 100 + '%';
    water.style.width = w / next.width * 100 + '%';
    water.style.height = h / next.height * 100 + '%';
    const density = Math.min(1.6, canvas.width / next.width);
    const bw = Math.max(1, Math.ceil(w * density)), bh = Math.max(1, Math.ceil(h * density));
    if (water.width !== bw || water.height !== bh) { water.width = bw; water.height = bh; }
    water.hidden = false;
  }

  return {
    paint(ctx, next, asset, hit) {
      scene = next;
      assets = asset;
      const view = painters.art(next, asset);
      const size = [canvas.width, canvas.height];
      const signature = [view, next.model.id, next.width, next.height, next.hero.h,
        Boolean(next.right.weapon || next.right.gear || next.right.tokens), ...size, next.model.accent];
      const changed = !art || signature.some((part, i) => part !== art[i]);
      if (changed) {
        fade?.cancel();
        reveal?.cancel();
        ghost.hidden = true;
        const animate = art?.[0] && view && (art[0] !== view || art[1] !== next.model.id || art[5] !== signature[5]) &&
          allowed() && typeof ghost.animate === 'function';
        if (animate) {
          ghost.width = back.width; ghost.height = back.height;
          ghostCtx.drawImage(back, 0, 0);
          ghost.hidden = false;
        }
        [back.width, back.height] = size;
        backCtx.setTransform(size[0] / next.width, 0, 0, size[1] / next.height, 0, 0);
        painters.backdrop(backCtx, next, asset);
        if (animate) {
          const animation = ghost.animate([{opacity: 1, transform: 'scale(1)'},
            {opacity: 0, transform: 'translateX(-1.8%) scale(1.045)'}],
          {duration: 540, easing: 'cubic-bezier(.19,.7,.23,1)', fill: 'forwards'});
          fade = animation;
          animation.onfinish = () => {
            if (fade === animation) ghost.hidden = true;
            animation.cancel();
          };
        } else if (!art?.[0] && view && allowed() && typeof back.animate === 'function') {
          reveal = back.animate([{opacity: .64, transform: 'scale(1.022) translateY(.7%)'},
            {opacity: 1, transform: 'none'}], {duration: 480, easing: 'cubic-bezier(.19,.7,.23,1)'});
        }
        art = signature;
      }

      ctx.clearRect(0, 0, next.width, next.height);
      painters.details(ctx, next, asset, hit, false);
      prepareWater(next);
      waterFrame(allowed() ? performance.now() / 1000 : 0);
      sync();
    },
    afterTargets() {
      const model = scene.model, next = new Map();
      for (const stat of [...model.attributes, ...model.core, ...model.readouts]) next.set(stat.stat, stat.numeric);
      if (previousStats && previousOperator === model.id && allowed()) {
        for (const button of stage.querySelectorAll('[data-ef-stat]')) {
          const key = button.dataset.efStat, value = next.get(key);
          if (!Number.isFinite(value) || !previousStats.has(key) || value === previousStats.get(key)) continue;
          button.animate?.([{backgroundColor: model.elementColor + '41', boxShadow: 'inset 3px 0 ' + model.elementColor},
            {backgroundColor: 'transparent', boxShadow: 'inset 0 0 transparent'}], {duration: 740, easing: 'ease-out'});
        }
      }
      previousStats = next;
      previousOperator = model.id;
    },
    destroy() {
      stop();
      fade?.cancel();
      reveal?.cancel();
      observer?.disconnect();
      motion.removeEventListener?.('change', sync);
      document.removeEventListener('visibilitychange', sync);
      for (const event of focusEvents) stage.removeEventListener(event, active);
      for (const node of [back, ghost, water]) node.remove();
      stage.classList.remove('ef-panorama-motion');
    },
  };
}
