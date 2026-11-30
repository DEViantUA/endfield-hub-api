"""Permanent Endfield loadout stats; combat triggers stay in effect descriptions."""
from collections import defaultdict
from math import floor, isfinite


ATTRIBUTES = ('strength', 'agility', 'intellect', 'will')
ELEMENTS = {'physical': 'damagePhysical', 'heat': 'damageHeat', 'electric': 'damageElectric',
            'cryo': 'damageCryo', 'nature': 'damageNature'}
PERCENTS = ('criticalRate', 'criticalDamage', 'healingReceived', 'treatmentEfficiency',
            'ultimateGain', 'damageAll', *ELEMENTS.values(), 'damageSkill', 'damageBattle',
            'damageCombo', 'damageUltimate', 'damageBasic', 'comboCooldown', 'staggerEfficiency',
            'damageTakenReduction')
DIRECT = ('defense', 'artsIntensity', *PERCENTS)
RATIO_FORMULAS = (6, 8)


def weapon_rank_bounds(weapon, build):
    if not weapon:
        return []
    phase = build.get('weapon_breakthrough')
    if phase is None:
        phase = next((i for i, cap in enumerate((20, 40, 60, 80, 90))
                      if build.get('weapon_level', 1) <= cap), 4)
    bounds = weapon['breakthroughs'].get(str(phase), {}).get('trait_bounds', [])
    bonus = weapon.get('rank_adjustments', {}).get(str(build.get('weapon_potential', 0)), [])
    result = []
    for i, trait in enumerate(weapon['essence']):
        cap = len(trait['values'])
        row = bounds[i] if i < len(bounds) else {}
        extra = bonus[i] if i < len(bonus) else [0, 0]
        lo = min(cap, row.get('lowerBound', 1) + extra[0])
        hi = min(cap, max(lo, row.get('upperBound', cap) + extra[1]))
        result.append((lo, hi))
    return result


def calculate_loadout_stats(card):
    """Percentages in values, baseline and terms are expressed in percentage points."""
    build, operator, weapon = card['build'], card['operator'], card['weapon']
    rules = operator['stat_rules']
    main, sub = operator['main_attribute'], operator['secondary_attribute']
    base = card['operator_level_stats']
    weapon_base = card['weapon_level_stats'].get('baseAttack', 0)
    traits = build.get('essence', [])
    ranks = [max(lo, min(hi, (traits[i] if i < len(traits) else 0) or lo))
             for i, (lo, hi) in enumerate(weapon_rank_bounds(weapon, build))]
    buckets, terms = defaultdict(lambda: [0, 0, 0, 0]), defaultdict(list)

    def record(key, source, ref, value, percent=False, gear_part=None):
        if value:
            term = {'source': source, 'ref': ref, 'value': round(value, 6), 'percent': percent}
            if gear_part is not None:
                term['gear_part'] = gear_part
            terms[key].append(term)

    def add(key, formula, value, source, ref, gear_part=None):
        key = main if key == '$main' else sub if key == '$sub' else key
        if formula not in (5, 6, 7, 8) or not isinstance(value, (int, float)) or not isfinite(value):
            return
        buckets[key][formula - 5] += value
        percent = key in PERCENTS or formula in RATIO_FORMULAS
        record(key, source, ref, value * (100 if percent else 1), percent, gear_part)

    def include(rows, source, ref):
        for key, formula, value in rows:
            add(key, formula, value, source, ref)

    for slot, item in card['gear'].items():
        add('defense', 5, item.get('defense', 0), 'gear', slot, 'defense')
        for i, stat in enumerate(item['stats']):
            for key in stat.get('affects', []):
                value = stat.get('effective_value', stat['value'])
                add(key, stat['modifier_type'], value / (100 if stat['percent'] else 1), 'gear', slot, str(i))
    for key, value in card['talent_attribute_bonuses'].items():
        add(key, 5, value, 'node', key)
    for rank, mods in operator.get('potential_modifiers', {}).items():
        if int(rank) <= build.get('potential', 0):
            include(mods, 'potential', rank)
    for talent in operator.get('combat_talents', []):
        index = build.get('talents', {}).get(talent['id'], 0) - 1
        if 0 <= index < len(talent['ranks']):
            include(talent['ranks'][index].get('modifiers', []), 'talent', talent['ranks'][index]['id'])
    for item in card['set_bonuses']:
        include(item.get('modifiers', []), 'set', item['id'])
    for i, rank in enumerate(ranks):
        trait = weapon['essence'][i]
        rows = trait.get('modifiers_by_rank', [])
        if 0 < rank <= len(rows):
            include(rows[rank - 1], 'trait', str(i))

    def composed(key, start, equipped):
        if not equipped:
            return start
        add_base, mult_base, add_final, mult_final = buckets[key]
        return ((start + add_base) * (1 + mult_base) + add_final) * (1 + mult_final)

    def snapshot(equipped):
        values = {key: floor(composed(key, base.get(key, 0), equipped) + 1e-8) for key in ATTRIBUTES}
        primary = values.get(main, 0) * rules['main_attack_rate']
        secondary = values.get(sub, 0) * rules['sub_attack_rate']
        strength = values['strength'] * rules['strength_hp']
        will = values['will'] * rules['will_healing']
        values['attack'] = floor(composed('attack', base.get('baseAttack', 0) + (weapon_base if equipped else 0),
                                          equipped) * (1 + primary + secondary) + 1e-8)
        values['health'] = floor(composed('health', base.get('baseHealth', 0) + strength, equipped) + 1e-8)
        defaults = {'criticalRate': rules['critical_rate'], 'criticalDamage': rules['critical_damage'],
                    'ultimateGain': rules['ultimate_gain'], 'healingReceived': will, 'comboCooldown': 1}
        for key in DIRECT:
            values[key] = round(composed(key, defaults.get(key, 0), equipped) * (100 if key in PERCENTS else 1), 6)
        element = ELEMENTS.get(operator.get('element'))
        values['elementBonus'] = round(values.get(element, 0) + values['damageAll'], 6)
        if equipped:
            for key in ATTRIBUTES:
                record(key, 'operator', key, base.get(key, 0))
            record('attack', 'operator', 'attack', base.get('baseAttack', 0))
            record('attack', 'weapon', '', weapon_base)
            record('attack', 'attribute', main, primary * 100, True)
            record('attack', 'attribute', sub, secondary * 100, True)
            record('health', 'operator', 'health', base.get('baseHealth', 0))
            record('health', 'attribute', 'strength', strength)
            record('healingReceived', 'attribute', 'will', will * 100, True)
            for key in ('criticalRate', 'criticalDamage', 'ultimateGain'):
                record(key, 'operator', key, defaults[key] * 100, True)
            terms['elementBonus'] = [*terms.get(element, []), *terms.get('damageAll', [])]
        return values

    return {'values': snapshot(True), 'baseline': snapshot(False), 'terms': dict(terms), 'weapon_ranks': ranks}
