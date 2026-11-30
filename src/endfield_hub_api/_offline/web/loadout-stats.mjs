// Live preview of the same permanent modifiers used by the Endfield card API.
const ATTRIBUTES = ['strength', 'agility', 'intellect', 'will'];
const ELEMENTS = {
  physical: 'damagePhysical', heat: 'damageHeat', electric: 'damageElectric',
  cryo: 'damageCryo', nature: 'damageNature',
};
export const PERCENT_STATS = new Set([
  'criticalRate', 'criticalDamage', 'healingReceived', 'treatmentEfficiency', 'ultimateGain',
  'damageAll', ...Object.values(ELEMENTS), 'damageSkill', 'damageBattle', 'damageCombo',
  'damageUltimate', 'damageBasic', 'comboCooldown', 'staggerEfficiency', 'damageTakenReduction', 'elementBonus',
]);
const DIRECT = ['defense', 'artsIntensity', ...[...PERCENT_STATS].filter(key => key !== 'elementBonus')];
const ROUND = v => Math.round(v * 1e6) / 1e6;
const FLOOR = v => Math.floor(v + 1e-8);
const CAPS = [20, 40, 60, 80, 90];

export function weaponRankBounds(weapon, build) {
  if (!weapon) return [];
  const phase = build.weapon_breakthrough ?? CAPS.findIndex(cap => (build.weapon_level || 1) <= cap);
  const bounds = weapon.breakthroughs?.[phase]?.trait_bounds || [];
  const bonus = weapon.rank_adjustments?.[build.weapon_potential] || [];
  return (weapon.essence || []).map((trait, i) => {
    const cap = trait.values.length;
    const {lowerBound = 1, upperBound = cap} = bounds[i] || {};
    const [extraLo = 0, extraHi = 0] = bonus[i] || [];
    const lo = Math.min(cap, lowerBound + extraLo);
    return [lo, Math.min(cap, Math.max(lo, upperBound + extraHi))];
  });
}

const effectiveRank = (rank, lo, hi) => Math.max(lo, Math.min(hi, rank || lo));

export function keepEssenceUpgrades(weapon, previous, next) {
  const before = weaponRankBounds(weapon, previous), after = weaponRankBounds(weapon, next);
  return (previous.essence || []).map((rank, i) => {
    if (!rank || !before[i] || !after[i]) return 0;
    const [oldMin, oldMax] = before[i], [min, max] = after[i];
    const extra = effectiveRank(rank, oldMin, oldMax) - oldMin;
    return extra ? Math.min(max, min + extra) : 0;
  });
}

export function calculateLoadoutStats(card) {
  const {build, operator, weapon} = card;
  const rules = operator.stat_rules;
  const main = operator.main_attribute, sub = operator.secondary_attribute;
  const base = card.operator_level_stats || {};
  const weaponBase = card.weapon_level_stats?.baseAttack ?? 0;
  const ranks = weaponRankBounds(weapon, build).map(([lo, hi], i) => effectiveRank(build.essence?.[i], lo, hi));
  if (!rules) return null;
  const buckets = new Map(), terms = {};
  function record(key, source, ref, value, percent = false, gearPart) {
    if (value) (terms[key] ||= []).push({source, ref, value: ROUND(value), percent,
      ...(gearPart !== undefined && {gear_part: gearPart})});
  }
  function add(key, formula, value, source, ref, gearPart) {
    key = key === '$main' ? main : key === '$sub' ? sub : key;
    if (!Number.isFinite(value) || ![5, 6, 7, 8].includes(formula)) return;
    if (!buckets.has(key)) buckets.set(key, [0, 0, 0, 0]);
    buckets.get(key)[formula - 5] += value;
    const percent = PERCENT_STATS.has(key) || formula === 6 || formula === 8;
    record(key, source, ref, value * (percent ? 100 : 1), percent, gearPart);
  }
  function include(rows, source, ref) {
    for (const [key, formula, value] of rows || []) add(key, formula, value, source, ref);
  }
  for (const [slot, item] of Object.entries(card.gear || {})) {
    if (!item) continue;
    add('defense', 5, item.defense, 'gear', slot, 'defense');
    for (const [i, stat] of (item.stats || []).entries()) for (const key of stat.affects || []) {
      add(key, stat.modifier_type, (stat.effective_value ?? stat.value) / (stat.percent ? 100 : 1), 'gear', slot, String(i));
    }
  }
  for (const [key, value] of Object.entries(card.talent_attribute_bonuses || {})) add(key, 5, value, 'node', key);
  for (const [rank, mods] of Object.entries(operator.potential_modifiers || {}))
    if (Number(rank) <= build.potential) include(mods, 'potential', rank);
  for (const talent of operator.combat_talents || []) {
    const rank = talent.ranks[(build.talents?.[talent.id] || 0) - 1];
    if (rank) include(rank.modifiers, 'talent', rank.id);
  }
  for (const item of card.set_bonuses || []) include(item.modifiers, 'set', item.id);
  ranks.forEach((rank, i) => {
    if (rank) include(weapon.essence[i].modifiers_by_rank?.[rank - 1], 'trait', String(i));
  });
  function composed(key, start, equipped) {
    const mods = equipped && buckets.get(key);
    return mods ? ((start + mods[0]) * (1 + mods[1]) + mods[2]) * (1 + mods[3]) : start;
  }
  function snapshot(equipped) {
    const values = Object.fromEntries(ATTRIBUTES.map(key => [key, FLOOR(composed(key, base[key] ?? 0, equipped))]));
    const primary = (values[main] || 0) * rules.main_attack_rate;
    const secondary = (values[sub] || 0) * rules.sub_attack_rate;
    const strength = values.strength * rules.strength_hp, will = values.will * rules.will_healing;
    values.attack = FLOOR(composed('attack', (base.baseAttack ?? 0) + (equipped ? weaponBase : 0), equipped) *
      (1 + primary + secondary));
    values.health = FLOOR(composed('health', (base.baseHealth ?? 0) + strength, equipped));
    const defaults = {criticalRate: rules.critical_rate, criticalDamage: rules.critical_damage,
      ultimateGain: rules.ultimate_gain, healingReceived: will, comboCooldown: 1};
    for (const key of DIRECT) values[key] = ROUND(composed(key, defaults[key] ?? 0, equipped) *
      (PERCENT_STATS.has(key) ? 100 : 1));
    const element = ELEMENTS[operator.element];
    values.elementBonus = ROUND((values[element] ?? 0) + values.damageAll);
    if (equipped) {
      for (const key of ATTRIBUTES) record(key, 'operator', key, base[key]);
      record('attack', 'operator', 'attack', base.baseAttack);
      record('attack', 'weapon', '', weaponBase);
      record('attack', 'attribute', main, primary * 100, true);
      record('attack', 'attribute', sub, secondary * 100, true);
      record('health', 'operator', 'health', base.baseHealth);
      record('health', 'attribute', 'strength', strength);
      record('healingReceived', 'attribute', 'will', will * 100, true);
      for (const key of ['criticalRate', 'criticalDamage', 'ultimateGain'])
        record(key, 'operator', key, defaults[key] * 100, true);
      terms.elementBonus = [...(terms[element] || []), ...(terms.damageAll || [])];
    }
    return values;
  }
  return {values: snapshot(true), baseline: snapshot(false), terms, weapon_ranks: ranks};
}
