"""Read public Endfield showcases from Enka and turn known gear into builder inputs."""
import json
import re
from functools import lru_cache

from . import catalog as c
from .loadout_stats import weapon_rank_bounds


UID = re.compile(r'[0-9]{1,20}')
URL = 'https://enka.network/api/ef/uid/'
MAX_RESPONSE = 1024 * 1024
MAX_OPERATORS = 32
REQUEST_TIMEOUT = 8
PROMOTIONS = {'charBreak20': 1, 'charBreak40': 2, 'charBreak60': 3, 'charBreak70': 4}
SKILL_IDS = {'basic': 'dispNormalAttackSkill', 'battle': 'normalSkill',
             'combo': 'comboSkill', 'ultimate': 'ultimateSkill'}
SKILL_SUFFIX = {'NormalAttack': 'basic', 'NormalSkill': 'battle', 'ComboSkill': 'combo',
                'UltimateSkill': 'ultimate'}


class EnkaError(Exception):
    def __init__(self, code, status, retry_after=None):
        super().__init__(code)
        self.code, self.status, self.retry_after = code, status, retry_after


@lru_cache(maxsize=1)
def ids():
    return json.loads((c.ROOT / 'enka_ids.json').read_text(encoding='utf-8'))


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value, cap=64):
    return value[:cap] if isinstance(value, list) else []


def _text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ''


def _num(value, low, high, default=None):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,5}', value):
        value = int(value)
    return value if type(value) is int and low <= value <= high else default


def _key(value):
    return str(value) if type(value) in (str, int) else ''


def _operator(row):
    key = _key(row.get('templateId'))
    return c.table('operators').get(ids()['operators'].get(key, key))


def _gear(raw, level, missing):
    gear, artificing = {}, {}
    for slot_row in _list(raw, 4):
        entry = _dict(slot_row)
        item = _dict(entry.get('value'))
        number = _key(item.get('templateid'))
        if not number or number == '0':
            continue
        definition = c.table('gear').get(ids()['gear'].get(number))
        if not definition or definition['min_level'] > level:
            missing.add('gear')
            continue
        slot = definition['slot']
        if slot == 'kit':
            slot = 'kit2' if _num(entry.get('key'), 0, 3) == 3 else 'kit1'
            if slot in gear and _num(entry.get('key'), 0, 3) is None:
                slot = 'kit2' if slot == 'kit1' else 'kit1'
        if slot not in c.GEAR_SLOTS or slot in gear:
            missing.add('gear')
            continue
        gear[slot] = definition['id']
        ranks = [0] * len(definition['stats'])
        for pair in _list(item.get('enhance')):
            pair = _dict(pair)
            index = _num(pair.get('key'), 1, len(ranks))
            if index is None:
                missing.add('artificing')
                continue
            rank = _num(pair.get('value', 0), 0, len(definition['stats'][index - 1]['upgrades']))
            if rank is None:
                missing.add('artificing')
            else:
                ranks[index - 1] = rank
        if any(ranks):
            artificing[slot] = ranks
    return gear, artificing


def _weapon(row, op, build, missing):
    number = _key(row.get('templateId'))
    if not number or number == '0':
        return
    weapon = c.table('weapons').get(ids()['weapons'].get(number))
    if not weapon or weapon['weapon_type'] != op['weapon_type']:
        missing.add('weapon')
        return
    level = _num(row.get('weaponLv'), 1, weapon['max_level'])
    if level is None:
        missing.add('weapon')
        return
    phase = c.phase_at(level)
    requested = _num(row.get('breakthroughLv'), phase, len(weapon['breakthroughs']) - 1, phase)
    if weapon['breakthroughs'][str(requested)]['level'] <= level:
        phase = requested
    build.update(weapon_id=weapon['id'], weapon_level=level, weapon_breakthrough=phase,
                 weapon_potential=_num(row.get('refineLv'), 0, 5, 0))
    bounds = weapon_rank_bounds(weapon, build)
    tags = ids()['weapon_tags'].get(weapon['id'], [])
    essence = [0] * len(bounds)
    for term in _list(_dict(row.get('attachedGem')).get('terms'), 3):
        term = _dict(term)
        tag = ids()['essence_terms'].get(_key(term.get('termNumId')))
        added = _num(term.get('cost'), 0, 9)
        if not tag or added is None:
            missing.add('essence_short')
            continue
        # Only an Essence affix matching the weapon skill's tag applies.
        if tag in tags:
            index = tags.index(tag)
            low, high = bounds[index]
            essence[index] = min(high, low + added) if added and high > low else 0
    if any(essence):
        build['essence'] = essence


def _loadout(row, op, level, potential):
    missing = set()
    talent = _dict(row.get('talent'))
    promotion = c.phase_at(level)
    hinted = PROMOTIONS.get(_key(talent.get('latestBreakNode')), 0)
    if hinted > promotion and level >= c.PROMOTION_CAPS[hinted - 1]:
        promotion = hinted
    raw_skills = _dict(row.get('skillInfo'))
    skill_keys = {_key(raw_skills.get(key)): stat for stat, key in SKILL_IDS.items() if raw_skills.get(key)}
    skill_caps = {s['id']: min(c.SKILL_CAPS[promotion], s['max_level']) for s in op['skills']}
    skills = {}
    for record in _list(raw_skills.get('levelInfo')):
        record = _dict(record)
        skill_id = _key(record.get('skillId'))
        key = skill_keys.get(skill_id) or SKILL_SUFFIX.get(skill_id.rsplit('_', 1)[-1])
        if key not in skill_caps:
            continue
        rank = _num(record.get('skillLevel'), 1, skill_caps[key])
        if rank is not None:
            skills[key] = rank
        else:
            missing.add('skills')

    active = {_key(x) for x in _list(talent.get('latestPassiveSkillNodes'))}
    ranks = {g['id']: rank['rank'] for g in op['combat_talents'] for rank in g['ranks']
             if rank['promotion'] <= promotion and rank['id'] in active}
    known_nodes = {n['id'] for n in op['attribute_nodes'] if n['promotion'] <= promotion}
    nodes = list(dict.fromkeys(x for x in _list(talent.get('attrNodes')) if isinstance(x, str) and x in known_nodes))
    gear, artificing = _gear(row.get('equip'), level, missing)
    build = {'operator_id': op['id'], 'level': level, 'potential': potential, 'promotion': promotion,
             'skills': skills, 'talents': ranks, 'attribute_nodes': nodes,
             'gear': gear, 'gear_artificing': artificing}
    _weapon(_dict(row.get('weapon')), op, build, missing)
    return c.normalize_build(build), sorted(missing)


def normalize_profile(uid, data):
    if not isinstance(data, dict) or 'playerInfo' not in data or (data.get('uid') and _key(data['uid']) != uid):
        raise EnkaError('enka_unavailable', 502)
    info = _dict(data.get('playerInfo'))
    if not info:
        raise EnkaError('enka_private', 404)
    card = _dict(info.get('businessCard'))
    region = _text(data.get('region'), 32)
    results, unknown = {}, set()
    # Full builds first. The business card may also list operators with hidden details.
    for group, full in ((info.get('charData'), True), (card.get('charList'), False)):
        for value in _list(group, MAX_OPERATORS):
            row = _dict(value)
            key = _key(row.get('templateId'))
            if not key or key == '0':
                continue
            op = _operator(row)
            if not op:
                unknown.add(ids()['operators'].get(key, key))
                continue
            level = _num(row.get('level'), 1, 90)
            if op['id'] in results or level is None:
                continue
            potential = _num(row.get('potentialLevel'), 0, 5, 0)
            build, missing = None, []
            if full:
                try:
                    build, missing = _loadout(row, op, level, potential)
                except c.Invalid:
                    missing = ['build']
            results[op['id']] = {
                'operator': {k: op[k] for k in ('id', 'name', 'icon', 'rarity', 'element')},
                'level': level, 'potential': potential, 'build': build, 'missing': missing,
            }
    return {'schema': 'endfield.enka.v1', 'source': 'enka',
            'source_url': 'https://enka.network/ef/' + uid + '/',
            'profile': {'uid': uid, 'nickname': _text(card.get('name'), 96), 'region': region,
                        'level': _num(card.get('adventureLevel'), 0, 200),
                        'world_level': _num(card.get('worldLevel'), 0, 100)},
            'operators': list(results.values()), 'unavailable_operators': len(unknown),
            'ttl': _num(data.get('ttl'), 0, 86400, 60)}
