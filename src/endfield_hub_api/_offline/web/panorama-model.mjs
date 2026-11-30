import {num, t} from './ui.mjs';
import {gameIcon} from './game-icons.mjs';
import {PERCENT_STATS, weaponRankBounds} from './loadout-stats.mjs?v=2';

const PANORAMA_ICONS = '/static/endfield/art/panorama-icons.webp';
// Native item_gem_rarity_5 and icon_wpngem_00 sprites from the pinned card art source.
const ESSENCE_ICON = '/static/endfield/art/essence.webp';
const ICONS = ['energy', 'critical', 'healing', 'comboDmg', 'battleDmg', 'ultimateDmg', 'basicDmg', 'arts', 'broken'];
const SLOTS = ['armor', 'gloves', 'kit1', 'kit2'];
const STAGES = [20, 40, 60, 80, 90];
const GEAR_GLYPHS = {
  Str: 'strength', Agi: 'agility', Wisd: 'intellect', Will: 'will', MaxHp: 'baseHealth', Atk: 'baseAttack',
  PhysicalDamageIncrease: 'physical', CrystAndPulseDamageIncrease: 'arts', FireAndNaturalDamageIncrease: 'arts',
  UltimateSpGainScalar: 'energy', CriticalRate: 'critical', HealOutputIncrease: 'healing',
  ComboSkillDamageIncrease: 'comboDmg', NormalSkillDamageIncrease: 'battleDmg',
  UltimateSkillDamageIncrease: 'ultimateDmg', NormalAttackDamageIncrease: 'basicDmg', AllSkillDamageIncrease: 'battleDmg',
  SpellDamageIncrease: 'arts', PhysicalAndSpellInflictionEnhance: 'arts',
  DamageToBrokenUnitIncrease: 'broken', AllDamageTakenScalar: 'defense',
};
const TRAIT_GLYPHS = {
  strength: 'strength', agility: 'agility', intellect: 'intellect', will: 'will',
  attack: 'baseAttack', health: 'baseHealth', defense: 'defense', criticalRate: 'critical', criticalDamage: 'critical',
  damageCryo: 'cryo', damageElectric: 'electric', damageHeat: 'heat', damageNature: 'nature',
  damagePhysical: 'physical', ultimateGain: 'energy', treatmentEfficiency: 'healing', artsIntensity: 'arts',
};
const ELEMENT_MODIFIERS = {
  physical: 'PhysicalDamageIncrease', cryo: 'CrystAndPulseDamageIncrease',
  electric: 'CrystAndPulseDamageIncrease', heat: 'FireAndNaturalDamageIncrease',
  nature: 'FireAndNaturalDamageIncrease',
};
const ELEMENT_INK = {cryo: '#28ccdb', electric: '#aa91ff', heat: '#ff866a', nature: '#a5db70', physical: '#dbbc8e'};
const signed = (value, percent = false) => Number.isFinite(value) ?
  (value > 0 ? '+' : '') + num(value) + (percent ? '%' : '') : '';

export function panoramaIcon(ctx, asset, key, b, opacity = 1) {
  if (gameIcon(ctx, asset, key, b, opacity)) return true;
  const i = ICONS.indexOf(key), img = asset(PANORAMA_ICONS);
  if (!img || i < 0) return false;
  const size = Math.min(b.w, b.h);
  ctx.save();
  ctx.globalAlpha *= opacity;
  ctx.drawImage(img, i % 3 * 64, Math.floor(i / 3) * 64, 64, 64,
    b.x + (b.w - size) / 2, b.y + (b.h - size) / 2, size, size);
  ctx.restore();
  return true;
}

export function panoramaModel(base, card) {
  const {build, operator, weapon, gear} = card;
  const equipped = SLOTS.filter(slot => gear[slot]);
  const statKey = stat => stat.id === 'Main' ? operator.main_attribute :
    stat.id === 'Sub' ? operator.secondary_attribute : GEAR_GLYPHS[stat.id];
  const tiles = equipped.map((slot, i) => {
    const item = gear[slot], tile = base.gear[i];
    return {
      ...tile,
      modifiers: (item.stats || []).map((stat, j) => ({
        ...tile.modifiers[j],
        key: stat.id === ELEMENT_MODIFIERS[operator.element] ? operator.element : statKey(stat),
        rank: stat.artificing || 0, cap: stat.upgrades?.length || 0,
      })),
    };
  });
  const traits = base.traits.map(row => {
    const trait = weapon.essence[row.index];
    const [raw, mode, value] = trait.modifiers_by_rank?.[row.rank - 1]?.[0] || [];
    const stat = raw === '$main' ? operator.main_attribute : raw === '$sub' ? operator.secondary_attribute : raw;
    const percent = PERCENT_STATS.has(stat) || mode === 6 || mode === 8;
    return {...row, cap: trait.values.length, key: TRAIT_GLYPHS[stat],
      value: signed(value * (percent ? 100 : 1), percent)};
  });
  const heroArt = operator.panorama_art;
  return {
    ...base, template: 'panorama', heroArt, maxLv: operator.max_level || 90,
    elementColor: ELEMENT_INK[operator.element] || base.elementColor,
    labels: {...base.labels, essence: t('essence_short')},
    weapon: base.weapon && {
      ...base.weapon, lv: build.weapon_level, maxLv: weapon.max_level || 90, rarity: weapon.rarity,
      potential: build.weapon_potential, breakthrough: build.weapon_breakthrough ?? STAGES.findIndex(cap => build.weapon_level <= cap),
      essenceIcon: ESSENCE_ICON, essenceActive: weaponRankBounds(weapon, build).some(([low], i) => base.ranks[i] > low),
    },
    skills: base.skills.map(skill => ({...skill, short: t('short_' + skill.id)})),
    gear: tiles,
    traits,
    // Do not wait for the multi-megabyte remote originals when the local art is present.
    assets: [...base.assets.filter(url => !heroArt || url !== base.splash && url !== base.wide),
      ...(heroArt ? [heroArt] : []), PANORAMA_ICONS, ...(traits.length ? [ESSENCE_ICON] : [])],
  };
}
