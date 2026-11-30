// A single atlas of native 1.6 sprites, from the game asset source on the Data & API page.
export const GAME_ATLAS = '/static/endfield/art/card-icons.webp';
const GLYPHS = [
  'heat', 'cryo', 'electric', 'nature', 'physical',
  'guard', 'striker', 'defender', 'caster', 'vanguard', 'supporter',
  'baseHealth', 'baseAttack', 'strength', 'agility', 'intellect', 'will',
  'elite0', 'elite1', 'elite2', 'elite3', 'elite4', 'level', 'rarity',
  'potential', 'potential_step', 'defense',
];

export function gameIcon(ctx, asset, key, b, opacity = 1) {
  const image = asset(GAME_ATLAS), i = GLYPHS.indexOf(key);
  if (!image || i < 0) return false;
  const size = Math.min(b.w, b.h);
  ctx.save();
  ctx.globalAlpha *= opacity;
  ctx.drawImage(image, i % 6 * 64, Math.floor(i / 6) * 64, 64, 64,
    b.x + (b.w - size) / 2, b.y + (b.h - size) / 2, size, size);
  ctx.restore();
  return true;
}
