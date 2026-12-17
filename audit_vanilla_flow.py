"""Trace player shout records against the winning official SSE masters, without deploying files."""
import argparse
import hashlib
import json
import mmap
import struct
import zlib
from collections import deque
from pathlib import Path

from verify import U16, U32, F32, effects, field, fields, subrecords, vmad

ROOT = Path(__file__).resolve().parent
MASTERS = ('Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'HearthFires.esm', 'Dragonborn.esm')
TYPES = {'SHOU', 'SPEL', 'MGEF', 'ENCH', 'PROJ', 'EXPL', 'HAZD', 'IPDS', 'IPCT', 'IMAD', 'COLL', 'ACTI', 'PERK', 'NPC_',
         'QUST', 'SMQN', 'FLST', 'KYWD', 'WOOP', 'GLOB', 'RACE'}
# Anchor the comparison in the playable Bethesda forms, including any left entirely inherited.
PLAYER_SHOUTS = {
    'Skyrim.esm': ('013E07', '02395A', '02F7BA', '032920', '032921', '03CD34', '03F9EA',
                   '044250', '046B8C', '048AC9', '05196A', '05D16B', '05FC77', '07097B',
                   '07097C', '07097D', '07097E', '07097F', '070980', '070981'),
    'Dawnguard.esm': ('0030D2', '007CB6', '008A62'),
    'Dragonborn.esm': ('0179D8', '01DF92', '0200C0', '02AD09'),
}
QUESTS_WITH_SCRIPTS = {'Dawnguard.esm:00C73A', 'Skyrim.esm:10D9F1'}
# Follow explicit record links. A script property can also name a removal target.
# NPC magic is optional; quest events are not executed by this static trace.
FOLLOW = {'SPEL', 'ENCH', 'MGEF', 'PROJ', 'EXPL', 'HAZD', 'IPDS', 'IPCT', 'FLST', 'ACTI', 'PERK'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_groups(path, types=None):
    if types is None:
        types = TYPES
    rows = {}
    with path.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        assert data[:4] == b'TES4'
        group = 24 + U32(data, 4)
        masters = [v.rstrip(b'\0').decode() for t, v in subrecords(data[24:group]) if t == 'MAST']
        masters.append(path.name)
        while group < len(data):
            assert data[group:group+4] == b'GRUP'
            end = group + U32(data, group+4)
            assert group + 24 <= end <= len(data)
            kind = data[group+8:group+12].decode('ascii')
            if kind in types:
                pos = group + 24
                while pos < end:
                    size, flags, fid = struct.unpack_from('<III', data, pos+4)
                    if data[pos:pos+4] == b'GRUP':  # Nested dialogue or quest child groups.
                        assert 24 <= size <= end-pos
                        pos += size
                        continue
                    assert pos+24+size <= end and data[pos:pos+4] == kind.encode()
                    raw = data[pos+24:pos+24+size]
                    if flags & 0x40000:
                        raw_size = U32(raw)
                        raw = zlib.decompress(raw[4:])
                        assert len(raw) == raw_size
                    items = list(subrecords(raw))
                    name = next((v.rstrip(b'\0').decode('utf-8', 'replace') for t,v in items if t == 'EDID'), '')
                    row = dict(tag=kind, fid=fid, edid=name, fields=items, masters=masters, file=path.name)
                    rows[form(row, fid)] = row
                    pos += 24+size
            group = end
    return rows


def form(row, raw_id):
    if not raw_id:
        return None
    return f"{row['masters'][raw_id >> 24]}:{raw_id & 0xffffff:06X}"


def describe(row):
    kind = row['tag']
    out = dict(type=kind, editor=row['edid'], provider=row['file'])
    links = []
    def ref(raw_id):
        name = form(row, raw_id)
        if name:
            links.append(name)
        return name
    if kind == 'SHOU':
        out['spells'] = [ref(U32(word,4)) for word in fields(row,'SNAM')]
    elif kind in {'SPEL', 'ENCH'}:
        if kind == 'SPEL':
            b = field(row, 'SPIT')
            out.update(flags=hex(U32(b,4)), spellType=U32(b,8), cast=U32(b,16), delivery=U32(b,20), range=F32(b,28))
        out['effects'] = [
            dict(effect=ref(e['id']), magnitude=e['mag'], area=e['area'], duration=e['duration'],
                 conditions=[b.hex() for b in e['conditions']])
            for e in effects(row)]
    elif kind == 'MGEF':
        b = field(row, 'DATA')
        out.update(flags=hex(U32(b)), archetype=U32(b,64), actorValue=struct.unpack_from('<i',b,68)[0],
                   secondActorValue=struct.unpack_from('<i',b,88)[0], secondActorValueWeight=F32(b,60),
                   cast=U32(b,80), delivery=U32(b,84), school=struct.unpack_from('<i',b,12)[0],
                   skillUsage=F32(b,104), keywords=[form(row,v[0]) for kw in fields(row,'KWDA')
                                                    for v in struct.iter_unpack('<I',kw)])
        for role, offset in (('associated',8),('projectile',72),('explosion',76),('castArt',92),
                             ('hitArt',96),('impactSet',100),('equipAbility',128),('imageSpace',132),('perk',136)):
            if U32(b,offset):
                out[role] = ref(U32(b,offset))
        out['conditions'] = [v.hex() for v in fields(row,'CTDA')]
        out['scriptAIScore'], out['scriptAIDelay'] = struct.unpack_from('<2f',b,144)
    elif kind == 'PROJ':
        b = field(row,'DATA')
        out.update(flags=hex(U16(b)), projectileType=U16(b,2), gravity=F32(b,4), speed=F32(b,8),
                   range=F32(b,12), explosion=ref(U32(b,36)), impactForce=F32(b,52),
                   spread=F32(b,68), collisionRadius=F32(b,72))
    elif kind == 'EXPL':
        b = field(row,'DATA')
        out['placed'] = ref(U32(b,16))
        out['impactSet'] = ref(U32(b,12))
        out['enchantment'] = next((ref(U32(v)) for v in fields(row,'EITM')), None)
    elif kind == 'HAZD':
        b = field(row,'DATA')
        out['spell'] = ref(U32(b,24))
        out['impactSet'] = ref(U32(b,32))
    elif kind == 'IPDS':
        out['impacts'] = [ref(U32(pair,4)) for pair in fields(row,'PNAM')]
    elif kind == 'IPCT':
        out['hazard'] = next((ref(U32(v)) for v in fields(row,'NAM2')), None)
    elif kind == 'FLST':
        out['members'] = [ref(U32(v)) for v in fields(row,'LNAM')]
    elif kind == 'PERK':
        entries = []
        current = None
        for tag,b in row['fields']:
            if tag == 'PRKE':
                current = dict(kind=b[0], rank=b[1], priority=b[2], conditions=[])
                entries.append(current)
            elif tag == 'PRKF':
                current = None
            elif current is not None:
                if tag == 'DATA' and current['kind'] == 1:
                    current['ability'] = ref(U32(b))
                elif tag == 'DATA' and current['kind'] == 2:
                    current.update(entryPoint=b[0],function=b[1],tabs=b[2])
                elif tag in ('PRKC','CTDA','EPFT','EPFD'):
                    current['conditions'].append([tag,b.hex()])
        out['entries'] = entries
    if kind in ('PROJ','EXPL','HAZD','ACTI') and fields(row,'MODL'):
        out['model'] = field(row,'MODL').rstrip(b'\0').decode('utf8','replace')
    if kind in ('MGEF','ACTI','NPC_','EXPL') or form(row, row['fid']) in QUESTS_WITH_SCRIPTS:
        scripts = {}
        for name,props in vmad(row):
            values = {}
            for key,t,v in props:
                if t == 1:
                    v = ref(v)
                elif t == 11:
                    v = [ref(x) for x in v]
                values[key] = v
            scripts[name] = values
        out['scripts'] = scripts
    if kind == 'NPC_':
        for role, tag in (('class', 'CNAM'), ('outfit', 'DOFT'), ('combatStyle', 'ZNAM')):
            out[role] = next((form(row, U32(v)) for v in fields(row, tag)), None)
        out['inventory'] = [dict(item=form(row, U32(v)), count=struct.unpack_from('<i', v, 4)[0])
                            for v in fields(row, 'CNTO')]
        out['spells'] = [form(row,U32(v)) for v in fields(row,'SPLO')]
        out['perks'] = [form(row,U32(v)) for v in fields(row,'PRKR')]
    if kind == 'QUST':
        out['stages'] = [U16(v) for v in fields(row, 'INDX')]
    if kind == 'SMQN':
        out['quests'] = [ref(U32(v)) for v in fields(row, 'NNAM')]
        out['conditions'] = [v.hex() for v in fields(row, 'CTDA')]
    return out, links


def trace(db, initial, *, include_actor_magic=False):
    follow = (FOLLOW | {'SHOU','NPC_'}) if include_actor_magic else FOLLOW
    allowed = follow | {'NPC_','QUST'}
    queue = deque(initial)
    result = {}
    while queue:
        key = queue.popleft()
        if key in result or key not in db:
            continue
        row = db[key]
        info, links = describe(row)
        result[key] = info
        if include_actor_magic and row['tag'] == 'NPC_':
            # Inspect the summon and its templates' spells, shouts and perks.
            # Its possessions and unrelated quest references do not cast the player shout.
            links = [form(row,U32(v)) for tag in ('SPLO','PRKR','TPLT') for v in fields(row,tag)]
        if row['tag'] in follow:
            queue.extend(k for k in links if k in db and db[k]['tag'] in allowed)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game_data',type=Path)
    parser.add_argument('--plugin',type=Path,default=ROOT/'package'/'Ysmir - Shout System Overhaul.esp')
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    baseline, sources = {}, {}
    for filename in MASTERS:
        path = args.game_data/filename
        baseline.update(read_groups(path))
        sources[filename] = digest(path)
    patch = read_groups(args.plugin)
    merged = baseline | patch
    sources[args.plugin.name] = digest(args.plugin)
    shouts = sorted(f'{master}:{local_id}' for master, ids in PLAYER_SHOUTS.items() for local_id in ids)
    ranks = []
    starting = {'official':set(),'ysmir':set()}
    for key in shouts:
        vanilla, new = baseline[key], merged[key]
        before, after = fields(vanilla,'SNAM'), fields(new,'SNAM')
        assert len(before)==len(after)==3
        for rank,(old_word,new_word) in enumerate(zip(before,after),1):
            slot = dict(shout=key,name=vanilla['edid'],rank=rank)
            for side,row,word in [('official',vanilla,old_word),('ysmir',new,new_word)]:
                spell = form(row,U32(word,4))
                slot[side] = dict(word=form(row,U32(word)),spell=spell,recovery=F32(word,8))
                starting[side].add(spell)
            ranks.append(slot)
    assert len(shouts)==27 and len(ranks)==81
    extra = ['Skyrim.esm:0D8C33','Skyrim.esm:10A2DA','Skyrim.esm:10A2DB','Skyrim.esm:10D9F0','Skyrim.esm:10D9F1',
             'Skyrim.esm:10387F','Dawnguard.esm:00C73A','Dragonborn.esm:0265AA','Dragonborn.esm:01DF9B']
    extra += [k for k,v in patch.items() if v['tag']=='NPC_']
    graphs = {side:trace(db,sorted(starting[side].union(extra))) for side,db in [('official',baseline),('ysmir',merged)]}
    manifest = {r['file']:r['masters'] for r in merged.values()}
    # Spell and shout records outside the 81 slots can reuse these same magic effects and voice spells.
    shared = {}
    modified_effects = {key for key, row in patch.items() if row['tag'] == 'MGEF' and key in baseline}
    for key, row in baseline.items():
        if row['tag'] == 'SPEL' and key not in starting['official']:
            targets = {form(row, U32(v)) for v in fields(row, 'EFID')} & modified_effects
        elif row['tag'] == 'SHOU' and key not in shouts:
            targets = {form(row, U32(v, 4)) for v in fields(row, 'SNAM')} & starting['official']
        else:
            continue
        for target in targets:
            shared.setdefault(target, {})[key] = row['edid']
    output = dict(sources=sources, fileFormIDOrder=manifest, ranks=ranks,
                  otherOfficialUsers={key: dict(sorted(shared[key].items())) for key in sorted(shared)},
                  note='CTDA bytes use the provider file master order. VMAD links are references; their use is determined by the script. NPCs and quests are boundaries.',
                  official=graphs['official'],ysmir=graphs['ysmir'])
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    print(f"{len(shouts)} shouts, {len(ranks)} ranks, {len(starting['official'])} distinct official voice spells")


if __name__ == '__main__':
    main()

