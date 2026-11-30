"""Read the bundled Endfield snapshot and calculate plans from its records."""
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .artwork import SOURCE, SPRITES, operator_art
from .loadout_stats import calculate_loadout_stats


ROOT = Path(__file__).with_name('data')
KINDS = ('operators', 'weapons', 'gear', 'items', 'enemies', 'recipes')
GEAR_SLOTS = {'armor': 'armor', 'gloves': 'gloves', 'kit1': 'kit', 'kit2': 'kit'}
PROMOTION_CAPS = (20, 40, 60, 80, 90)
SKILL_CAPS = (1, 3, 6, 9, 12)
CARD_TEMPLATES = ('talos', 'expedition', 'panorama')


class Invalid(ValueError):
    def __init__(self, field, code='invalid_value'):
        super().__init__(field)
        self.field, self.code = field, code


@lru_cache(maxsize=None)
def table(kind):
    if kind not in (*KINDS, 'sets', 'meta', 'progression', 'announcements', 'loadout_nodes', 'stat_effects'):
        raise KeyError(kind)
    rows = json.loads((ROOT / f'{kind}.json').read_text(encoding='utf-8'))
    if kind == 'operators':
        nodes = table('loadout_nodes')
        effects = table('stat_effects')
        for key, row in rows.items():
            row.update(operator_art(key))
            row['stat_rules'] = effects['rules']
            row['potential_modifiers'] = effects['potentials'].get(key, {})
            data = nodes.get(key, {})
            row['attribute_nodes'] = data.get('attributes', [])
            labels = iter(row.get('talents', []))
            row['combat_talents'] = [
                {'id': group, 'icon': f"{SPRITES}/skillicon/{ranks[0]['icon']}.png", 'ranks': [
                    {**next(labels, {}), **{k: rank[k] for k in ('rank', 'promotion', 'id')},
                     'modifiers': effects['talents'].get(rank['id'], [])}
                    for rank in ranks]}
                for group, ranks in data.get('talents', {}).items()
            ]
    elif kind == 'weapons':
        effects = table('stat_effects')
        for key, row in rows.items():
            row['rank_adjustments'] = effects['rank_templates'].get(effects['weapon_templates'].get(key), {})
            row['essence'].extend(effects['weapon_traits'].get(key, []))
            for trait in row['essence']:
                trait['modifiers_by_rank'] = effects['traits'].get(trait['id'], [])
    elif kind == 'gear':
        effects = table('stat_effects')['gear']
        for row in rows.values():
            for stat in row['stats']:
                stat['affects'] = effects.get(stat['id'], [])
    elif kind == 'sets':
        effects = table('stat_effects')['sets']
        for key, row in rows.items():
            row['modifiers'] = effects.get(key, [])
    elif kind == 'meta':
        rows['sources'].append(SOURCE)
    return rows


def integer(value, field, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Invalid(field)
    return value


def text(value, field, limit):
    if not isinstance(value, str) or len(value.strip()) > limit or '\x00' in value:
        raise Invalid(field)
    return value.strip()


def object_value(value, field):
    if not isinstance(value, dict):
        raise Invalid(field)
    return value


def entity(kind, value, field, optional=False):
    if optional and value in ('', None):
        return None
    if not isinstance(value, str) or value not in table(kind):
        raise Invalid(field, 'unknown_item')
    return table(kind)[value]


def name(entry, lang='en'):
    values = entry.get('name', {})
    return values.get(lang) or values.get('en') or entry['id']


_INDEX_FIELDS = ('id', 'name', 'rarity', 'element', 'role', 'weapon_type', 'slot', 'splash', 'wide',
                 'set_id', 'icon', 'art', 'category', 'machine', 'outputs', 'seconds',
                 'min_level', 'machine_name')


@lru_cache(maxsize=len(KINDS))
def index(kind):
    return tuple({key: row[key] for key in _INDEX_FIELDS if key in row}
                 for row in table(kind).values())


def phase_at(level):
    return next(i for i, cap in enumerate(PROMOTION_CAPS) if level <= cap)


def normalize_loadout(raw, op):
    if raw.get('operator_id', op['id']) != op['id']:
        raise Invalid('operator_id')
    level = integer(raw.get('level', 1), 'level', 1, 90)
    minimum = phase_at(level)
    promotion = integer(raw.get('promotion', minimum), 'promotion', minimum, 4)
    if promotion and level < PROMOTION_CAPS[promotion - 1]:
        raise Invalid('promotion')
    weapon = entity('weapons', raw.get('weapon_id'), 'weapon_id', optional=True)
    if weapon and weapon['weapon_type'] != op['weapon_type']:
        raise Invalid('weapon_id', 'incompatible_weapon')
    gear = {}
    for slot, gear_id in object_value(raw.get('gear', {}), 'gear').items():
        if slot not in GEAR_SLOTS:
            raise Invalid('gear')
        item = entity('gear', gear_id, f'gear.{slot}', optional=True)
        if item and item['slot'] != GEAR_SLOTS[slot]:
            raise Invalid(f'gear.{slot}', 'incompatible_gear')
        if item and item.get('min_level', 1) > level:
            raise Invalid(f'gear.{slot}', 'gear_level')
        if item:
            gear[slot] = item['id']
    artificing = {}
    for slot, ranks in object_value(raw.get('gear_artificing', {}), 'gear_artificing').items():
        field = f'gear_artificing.{slot}'
        if slot not in gear or not isinstance(ranks, list):
            raise Invalid(field)
        stats = table('gear')[gear[slot]]['stats']
        if len(ranks) > len(stats):
            raise Invalid(field)
        ranks = [integer(rank, f'{field}.{i}', 0, len(stats[i].get('upgrades', [])))
                 for i, rank in enumerate(ranks)]
        if any(ranks):
            artificing[slot] = ranks
    possible_skills = {s['id']: s for s in op.get('skills', [])}
    levels = {}
    for key, value in object_value(raw.get('skills', {}), 'skills').items():
        if key not in possible_skills:
            raise Invalid('skills')
        levels[key] = integer(value, f'skills.{key}', 1,
                              min(SKILL_CAPS[promotion], possible_skills[key].get('max_level', 12)))
    talents = {}
    possible_talents = {t['id']: t for t in op['combat_talents']}
    for key, value in object_value(raw.get('talents', {}), 'talents').items():
        if key not in possible_talents:
            raise Invalid('talents')
        rank = integer(value, f'talents.{key}', 0, len(possible_talents[key]['ranks']))
        if rank:
            if possible_talents[key]['ranks'][rank - 1]['promotion'] > promotion:
                raise Invalid(f'talents.{key}', 'talent_promotion')
            talents[key] = rank
    nodes = raw.get('attribute_nodes', [])
    if not isinstance(nodes, list) or len(nodes) > len(op['attribute_nodes']) or any(not isinstance(n, str) for n in nodes):
        raise Invalid('attribute_nodes')
    valid_nodes = {n['id'] for n in op['attribute_nodes'] if n['promotion'] <= promotion}
    if len(set(nodes)) != len(nodes) or not set(nodes).issubset(valid_nodes):
        raise Invalid('attribute_nodes')
    weapon_data = {}
    if weapon:
        wl = integer(raw.get('weapon_level', 1), 'weapon_level', 1, weapon.get('max_level', 90))
        wp = integer(raw.get('weapon_potential', 0), 'weapon_potential', 0, 5)
        phases = weapon['breakthroughs']
        breakthrough = integer(raw.get('weapon_breakthrough', phase_at(wl)), 'weapon_breakthrough',
                               phase_at(wl), len(phases) - 1)
        if phases[str(breakthrough)]['level'] > wl:
            raise Invalid('weapon_breakthrough')
        essence = raw.get('essence', [])
        affixes = weapon.get('essence', [])
        if not isinstance(essence, list) or len(essence) > len(affixes):
            raise Invalid('essence')
        essence = [integer(v, 'essence', 0, len(affixes[i]['values'])) for i, v in enumerate(essence)]
        weapon_data.update(weapon_id=weapon['id'], weapon_level=wl, weapon_potential=wp,
                           weapon_breakthrough=breakthrough, essence=essence)
    return {
        'operator_id': op['id'], 'level': level, 'promotion': promotion,
        'potential': integer(raw.get('potential', 0), 'potential', 0, 5),
        'skills': levels, 'talents': talents, 'attribute_nodes': nodes,
        'gear': gear, 'gear_artificing': artificing, **weapon_data,
    }


def normalize_build(raw):
    raw = object_value(raw, 'build')
    op = entity('operators', raw.get('operator_id'), 'operator_id')
    lead = normalize_loadout(raw, op)
    team = raw.get('team', [])
    if not isinstance(team, list) or len(team) > 3:
        raise Invalid('team')
    team = [entity('operators', v, 'team')['id'] for v in team]
    if op['id'] in team or len(set(team)) != len(team):
        raise Invalid('team', 'duplicate_operator')
    members = {}
    for key, value in object_value(raw.get('team_loadouts', {}), 'team_loadouts').items():
        field = f'team_loadouts.{key}'
        if key not in team:
            raise Invalid('team_loadouts')
        value = object_value(value, field)
        if 'team' in value or 'team_loadouts' in value:
            raise Invalid(field)
        try:
            members[key] = normalize_loadout(value, table('operators')[key])
        except Invalid as err:
            raise Invalid(f'{field}.{err.field}', err.code) from err
    accent = raw.get('accent', 'element')
    if accent not in ('element', 'signal', 'glacier', 'violet'):
        raise Invalid('accent')
    template = raw.get('template', 'talos')
    if template not in CARD_TEMPLATES:
        raise Invalid('template')
    return {
        **lead,
        'title': text(raw.get('title', ''), 'title', 80),
        'notes': text(raw.get('notes', ''), 'notes', 1200),
        'team': team, 'team_loadouts': members, 'accent': accent, 'template': template,
    }


def level_values(entity_row, level):
    """Rows are exact level-indexed values from the source, with no extrapolation."""
    curve = entity_row.get('base_curve')
    if curve and 1 <= level <= len(curve['attack']):
        i = level - 1
        return {**{k: round(base + growth * i, 4) for k, (base, growth) in curve['attributes'].items()},
                'baseAttack': curve['attack'][i], 'baseHealth': curve['health'][i]}
    return entity_row.get('level_stats', {}).get(str(level), {})


def weapon_curve(weapon):
    return table('progression')['weapon_curves'][weapon['curve']]


def _gear_card(row, ranks):
    stats = []
    for i, stat in enumerate(row['stats']):
        rank = ranks[i] if i < len(ranks) else 0
        stats.append({**stat, 'artificing': rank,
                      'effective_value': stat['upgrades'][rank - 1] if rank else stat['value']})
    return {**row, 'stats': stats}


def _loadout_card(build):
    operator = table('operators').get(build.get('operator_id'))
    weapon = table('weapons').get(build.get('weapon_id'))
    gear = {slot: _gear_card(table('gear')[value], build.get('gear_artificing', {}).get(slot, []))
            for slot, value in build.get('gear', {}).items()
            if value in table('gear')}
    sets = Counter(r.get('set_id') for r in gear.values() if r.get('set_id'))
    bonuses = [{**table('sets')[s], 'pieces': n} for s, n in sets.items()
               if s in table('sets') and n >= table('sets')[s]['required']]
    attributes = Counter()
    selected = set(build.get('attribute_nodes', []))
    for node in (operator or {}).get('attribute_nodes', []):
        if node['id'] in selected:
            attributes.update(node['bonuses'])
    card = {
        'build': build, 'operator': operator, 'weapon': weapon, 'gear': gear,
        'set_bonuses': bonuses,
        'talent_attribute_bonuses': dict(attributes),
        'operator_level_stats': level_values(operator or {}, build['level']),
        'weapon_level_stats': {
            'baseAttack': weapon_curve(weapon)[build['weapon_level'] - 1]['baseAttack'],
            'breakthrough': build.get('weapon_breakthrough', phase_at(build['weapon_level'])),
        } if weapon else {},
    }
    if operator:
        card['loadout_stats'] = calculate_loadout_stats(card)
    return card


def build_card(build):
    members = build.get('team_loadouts', {})
    team = [table('operators')[key] for key in build.get('team', []) if key in table('operators')]
    return {
        **_loadout_card(build),
        'schema': 'endfield.card.v1', 'catalog_version': table('meta')['version'],
        'team': team,
        'team_cards': {op['id']: _loadout_card(members[op['id']]) for op in team if op['id'] in members},
    }


def level_plan(kind, item_id, start, target):
    if kind not in ('operators', 'weapons'):
        raise Invalid('kind')
    row = entity(kind, item_id, 'id')
    limit = row.get('max_level', 90)
    start = integer(start, 'start', 1, limit)
    target = integer(target, 'target', start, limit)
    progress = table('progression')
    steps = progress['operator_levels'] if kind == 'operators' else {
        str(i): step for i, step in enumerate(weapon_curve(row), 1)}
    # Phase-specific materials are only listed when their counts are in the source.
    caps = row.get('caps', PROMOTION_CAPS)
    currency = xp = 0
    for lv in range(start, target):
        if str(lv) not in steps:
            break
        xp += steps[str(lv)]['xp']
        currency += steps[str(lv)]['currency']
    else:
        mats = Counter()
        transitions = []
        for phase, cap in enumerate(caps[:-1], 1):
            if start <= cap < target:
                breakthrough = row.get('breakthroughs', {}).get(str(phase), {})
                costs = breakthrough.get('items', row.get('promotion_costs', {}).get(str(phase), {}))
                currency += breakthrough.get('currency', 0)
                transitions.append({'phase': phase, 'at_level': cap, 'items': costs,
                                    'currency': breakthrough.get('currency')})
                mats.update(costs)
        return {'id': row['id'], 'start': start, 'target': target, 'xp': xp,
                'currency': currency, 'materials': dict(mats), 'promotions': transitions,
                'promotion_costs_complete': all(p['items'] for p in transitions)}
    raise Invalid('kind', 'progression_unavailable')


@lru_cache(maxsize=1)
def recipes_by_output():
    result = defaultdict(list)
    for recipe in table('recipes').values():
        for key in recipe['outputs']:
            result[key].append(recipe)
    return result


def factory_plan(raw):
    raw = object_value(raw, 'plan')
    item = entity('items', raw.get('item_id'), 'item_id')['id']
    rate = raw.get('per_minute')
    if type(rate) not in (int, float) or not 0.01 <= rate <= 100_000:
        raise Invalid('per_minute')
    choices = object_value(raw.get('recipes', {}), 'recipes')
    for output, recipe_id in choices.items():
        if not isinstance(recipe_id, str) or not any(r['id'] == recipe_id for r in recipes_by_output().get(output, ())):
            raise Invalid('recipes')
    demand, feed, surplus, warnings = defaultdict(float), defaultdict(float), defaultdict(float), set()
    visited = 0

    def expand(key, amount, path):
        nonlocal visited
        visited += 1
        if visited > 6000 or len(path) > 24 or not math.isfinite(amount) or amount > 1e10:
            raise Invalid('recipes', 'plan_too_complex')
        if key in path:
            warnings.add(key)
            feed[key] += amount
            return
        candidates = recipes_by_output().get(key, ())
        valid = [r for r in candidates if r['id'] == choices[key]] if key in choices else [
            r for r in candidates if key not in r['inputs'] and not path.intersection(r['inputs'])
        ]
        if not valid:
            if candidates:
                warnings.add(key)
            feed[key] += amount
            return
        recipe = valid[0]
        cycles = amount / recipe['outputs'][key]
        demand[recipe['id']] += cycles
        for output, count in recipe['outputs'].items():
            if output != key:
                surplus[output] += count * cycles
        for material, count in recipe['inputs'].items():
            expand(material, count * cycles, path | {key})

    expand(item, rate, set())
    return {'item_id': item, 'per_minute': rate,
            'steps': [{'recipe_id': rid, 'cycles_per_minute': cycles,
                       'machines': max(1, math.ceil(cycles * table('recipes')[rid]['seconds'] / 60 - 1e-10))}
                      for rid, cycles in reversed(list(demand.items()))],
            'feed_per_minute': dict(feed), 'byproducts_per_minute': dict(surplus),
            'cycles_cut_at': sorted(warnings)}
