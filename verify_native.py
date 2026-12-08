"""Compare the delivered player voices to the winning official game records."""
import math
import os
import hashlib
import json
import struct
from pathlib import Path

from audit_vanilla_flow import MASTERS, PLAYER_SHOUTS, describe as trace_record, form, read_groups, trace
from verify import U16, U32, F32, effects, entries, field, fields, read_records, vmad


def describe(row):
    return trace_record(row)[0]


def verify_breath_walls(original, output, named, eligible, fixed, durations, check):
    def stock(fid):
        key = f'Skyrim.esm:{fid:06X}'
        assert key not in output, ('Shared form overridden', key)
        return original[key]

    def materials(row):
        return [struct.unpack('<II', data) for data in fields(row, 'PNAM')]

    for element, ranks, wall_id, contact_id, damage_id, hand_spell in (
            ('Fire', (0x20E16, 0x562EA, 0x562EB), 0x8F3EE, 0x8F3F1, 0x8F3F2, 0x35D7F),
            ('Frost', (0x5D16F, 0x5D170, 0x5D171), 0x8F3F4, 0x8F3F5, 0x3E07B, 0x35D80)):
        prefix = f'YSMR_{element}BreathWall'
        wall, contact, damage = (named[prefix + suffix] for suffix in ('Hazard', 'Spell', 'Damage'))
        original_wall, original_contact, original_damage = map(stock, (wall_id, contact_id, damage_id))
        assert (wall['tag'], contact['tag'], damage['tag']) == ('HAZD', 'SPEL', 'MGEF')
        data, vanilla = field(wall, 'DATA'), field(original_wall, 'DATA')
        assert data[:24] == vanilla[:24] and data[28:] == vanilla[28:] and F32(data, 8) == 30
        assert field(wall, 'MODL') == field(original_wall, 'MODL')
        assert U32(data, 24) == contact['fid'] and U32(vanilla, 24) == contact_id
        assert field(contact, 'SPIT') == field(original_contact, 'SPIT')
        expected = effects(original_contact)
        assert expected[0]['id'] == damage_id and expected[0]['mag'] == 20 and expected[0]['duration'] == 1
        if element == 'Frost':
            assert expected[1]['id'] == stock(0xB72A0)['fid']
        expected[0]['id'] = damage['fid']
        assert effects(contact) == expected
        assert field(damage, 'DATA') == field(original_damage, 'DATA') and U32(field(damage, 'DATA')) & (1 << 21)
        assert field(damage, 'KWDA') == field(original_damage, 'KWDA') + struct.pack('<I', 0x46B99)
        contact_key = form(contact, contact['fid'])
        assert contact_key in eligible & durations and contact_key not in fixed
        for shared in (stock(hand_spell), original_contact):
            assert form(shared, shared['fid']) not in eligible
            for entry in effects(shared):
                base = original[form(shared, entry['id'])]
                keywords = [kw for group in fields(base, 'KWDA') for (kw,) in struct.iter_unpack('<I', group)]
                assert 0x46B99 not in keywords
        ordinary_effect = stock(effects(stock(hand_spell))[0]['id'])
        ordinary_set = stock(U32(field(ordinary_effect, 'DATA'), 100))
        for _, impact_id in materials(ordinary_set):
            for hazard_link in fields(stock(impact_id), 'NAM2'):
                stock(U32(hazard_link))

        seen_sets, seen_impacts = set(), set()
        for rank in ranks:
            breath_key = f'Skyrim.esm:{rank:06X}'
            source_set = stock(U32(field(original[breath_key], 'DATA'), 100))
            breath = output[breath_key]
            target_set = output[form(breath, U32(field(breath, 'DATA'), 100))]
            assert target_set['edid'] == prefix + '_' + source_set['edid']
            seen_sets.add(target_set['fid'])
            for (mat, old_id), (new_mat, new_id) in zip(materials(source_set), materials(target_set), strict=True):
                assert mat == new_mat
                old = stock(old_id)
                if not fields(old, 'NAM2'):
                    assert old_id == new_id, (element, rank, mat)
                    continue
                impact = output[form(target_set, new_id)]
                assert impact['edid'] == prefix + '_' + old['edid'] and U32(field(impact, 'NAM2')) == wall['fid']
                for tag in ('MODL', 'DATA', 'DODT', 'DNAM', 'ENAM', 'SNAM', 'NAM1'):
                    assert fields(impact, tag) == fields(old, tag), (impact['edid'], tag)
                seen_impacts.add(new_id)
        assert (len(seen_sets), len(seen_impacts)) == ((2, 4) if element == 'Fire' else (1, 2))
        check(True, f'{element} Breath preserves the material and impact routes at all three ranks. Only existing hazards become dedicated 30-second walls with soul-scaled contact damage; the ordinary wall spell and its ground hazards stay vanilla')


def verify_fury(original, byid, named, ranks, key, power, eligible, fixed, durations, check):
    def members(row):
        return [U32(v) for v in fields(row, 'LNAM')]

    def props(row):
        (script, values), = vmad(row)
        assert script == 'YSMR_ElementalFury'
        return {name: byid[fid] if fid in byid else fid for name, kind, fid in values if kind == 1}

    def gates(row):
        return [(c[0], U16(c, 8), F32(c, 4), U32(c, 12), U32(c, 20)) for c in fields(row, 'CTDA')]

    def close(a, b):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)

    masks = ('Wind', 'Fire', 'Frost', 'FrostFire', 'Shock', 'FireShock', 'FrostShock', 'Chaos')
    carrier = byid[0x2C56F]
    enchant = byid[0x2C594]
    data = field(carrier, 'DATA')
    assert (U32(data, 64), U32(data, 8), U32(data, 68)) == (39, enchant['fid'], 85)
    native = original[key(enchant['fid'])]
    assert field(enchant, 'ENIT') == field(native, 'ENIT')
    slots=effects(enchant)
    assert len(slots)==22 and slots[:1]==effects(native) and slots[0]['id']==0x2C593
    assert all(e['area']==0 and not e['conditions'] for e in slots)
    assert key(enchant['fid']) in eligible & durations and key(enchant['fid']) not in fixed
    rank_list=[named['YSMR_FuryRank'+str(i)]['fid'] for i in (1,2,3)]
    required=[(int(i<2),214,1,fid,1) for i,fid in enumerate(rank_list)]
    reset=byid[slots[1]['id']]
    assert gates(reset)==required and U32(field(reset,'DATA')) & 0x100 and slots[1]['duration']==0
    roll_keyword=named['YSMR_FuryRollKeyword']['fid']
    assert U32(field(reset,'KWDA'))==roll_keyword
    rolls=[byid[e['id']] for e in slots[2:5]]
    for i,roll in enumerate(rolls):
        assert roll['edid']=='YSMR_FuryRoll'+masks[1<<i] and slots[2+i]['duration']==1
        assert gates(roll)==required+[(160,77,50,0,0)] and not vmad(roll)
        assert field(roll,'KWDA')==field(reset,'KWDA') and not (U32(field(roll,'DATA'))&0x100)
    display_states=[]
    for mask,slot in enumerate(slots[14:]):
        contact=byid[slot['id']]
        assert contact['edid']=='YSMR_FuryContact'+masks[mask] and slot['duration']==0
        assert gates(contact)==required+[(0,214,int(bool(mask&(1<<bit))),r['fid'],0) for bit,r in enumerate(rolls)]
        assert (U32(field(contact,'DATA'),64),U32(field(contact,'DATA'),84))==(1,1)
        signal,=props(contact).values()
        display_states.append(signal['fid'])
    life = props(carrier)
    assert set(life) == {'Signals', 'ArtByMask', 'CurvedWeapons', 'Warhammer'}
    assert life['Warhammer'] == 0x6D930 and members(life['CurvedWeapons'])
    expected_models = json.loads((Path(__file__).parent/'builder/obj/fury-art/groups.json').read_bytes())
    assert len(expected_models) == len(masks)
    for label, models, state_id, sig_id, art_list_id in zip(
            masks, expected_models, display_states, members(life['Signals']), members(life['ArtByMask']), strict=True):
        signal = byid[state_id]
        slot, = effects(signal)
        assert signal['edid'] == 'YSMR_FuryDisplay'+label and U32(field(signal,'SPIT'),20)==0
        assert slot == dict(id=sig_id, mag=0, area=0, duration=0, conditions=[]) and not vmad(byid[sig_id])
        assert U32(field(byid[sig_id],'DATA')) & 0x600 == 0x600
        assert len(models) == 16 and len(members(byid[art_list_id])) == len(models)
        for i, (fx_id, model) in enumerate(zip(members(byid[art_list_id]), models, strict=True)):
            fx = byid[fx_id]
            art = byid[U32(field(fx,'DATA'))]
            assert fx['tag']=='RFCT' and art['tag']=='ARTO'
            path = field(art,'MODL').rstrip(b'\0').decode().replace(chr(92),'/')
            assert path == 'ysmir/fury/'+model+'.nif'
            # EAE reuses its right-hand models for two-handed weapons; the wind has two distinct nodes.
            hand = b'SHIELD' if i%2 and (label=='Wind' or i//2 not in (4,5,6)) else b'WEAPON'
            assert b'NamedNode&'+hand in (Path(__file__).parent/'package/meshes'/path).read_bytes(), model
    check(True, 'The original temporary ENCH contains three native random rolls, nine direct elemental damage entries, and eight mutually exclusive hand-art signals')
    speed_entries = [p for p in power if p['function']==5]
    assert len(speed_entries) == 3
    samples = []
    for rank, (voice, battle, template, bonus) in enumerate(zip(
            ranks(0x32921), ranks(0x302AD09), (0x2C46E,0x2C470,0x2C472), (.3,.5,.7), strict=True), 1):
        marker, speed = effects(voice)
        stock_speed, = effects(original[key(voice['fid'])])
        assert speed['id']==carrier['fid'] and speed['conditions']==stock_speed['conditions']==marker['conditions']
        assert speed['duration']==marker['duration']==15 and close(speed['mag'],1+bonus)
        assert marker['id']==rank_list[rank-1] and marker['mag']==0
        assert list(struct.unpack('<II',field(byid[marker['id']],'KWDA')))==[named['YSMR_FuryRankKeyword']['fid'],named['YSMR_FuryWeaponSpeed']['fid']]
        assert U32(field(byid[marker['id']],'DATA')) & 0x100 and not (U32(field(carrier,'DATA'))&0x100)
        ally = named[f'YSMR_BattleFuryAllySpell{rank}']
        outer, = effects(battle)
        relay = byid[outer['id']]
        assert (outer['area'],outer['duration'],outer['conditions'])==(25,60*rank,[])
        assert vmad(relay)==[('YSMR_BattleFury',[('AllyBuff',1,ally['fid'])])]
        assert U32(field(relay,'DATA')) & 0x600 == 0x600
        rules = gates(relay)
        stock_ally = original['Dragonborn.esm:03CECE']
        assert rules[::2]==[(1,700,1,0,0)]*4 and rules[1::2]==[c for c in gates(stock_ally) if c[1] in (560,715)]
        slot, = effects(ally)
        receiver = byid[slot['id']]
        receiver_data = field(receiver,'DATA')
        assert (U32(receiver_data,64), key(U32(receiver_data,8)), U32(receiver_data,84))==(39,'Dragonborn.esm:0200C7',3)
        assert form(stock_ally,U32(field(stock_ally,'DATA'),8))=='Dragonborn.esm:0200C7'
        assert close(slot['mag'],1+bonus) and (slot['duration'],slot['area'],slot['conditions'])==(60*rank,0,[])
        assert all(key(s['fid']) in eligible & fixed and key(s['fid']) not in durations for s in (voice,ally))
        entry, = [p for p in speed_entries if any(U32(c,12)==voice['fid'] for _,c in p['conditions'])]
        assert (entry['entry'],entry['tabs'],entry['values'][0])==(29,3,133) and close(entry['values'][1],.025*bonus)
        assert [(tab,c[0],U16(c,8),F32(c,4),U32(c,12)) for tab,c in entry['conditions']]==[
            (1,1,72,1,voice['fid']),(1,0,72,1,ally['fid'])]
        chaos = original[f'Dragonborn.esm:{template:06X}']
        native_ids=[]
        for bit,(actual,stock) in enumerate(zip(slots[5+(rank-1)*3:5+rank*3],effects(chaos),strict=True)):
            assert (actual['mag'],actual['duration'],actual['area'])==(stock['mag'],stock['duration'],stock['area'])==(10*rank,1,0)
            element=byid[actual['id']]
            src=original[form(chaos,stock['id'])]
            native_ids.append(element['fid'])
            assert gates(rolls[bit])[-1:]==gates(src) and element['edid']==f'YSMR_FuryChaos{masks[1<<bit]}{rank}'
            assert gates(element)==[(0,214,1,rank_list[rank-1],1),(0,214,1,rolls[bit]['fid'],0)]
            assert not vmad(element) and describe(element)['keywords']==describe(src)['keywords']+['Skyrim.esm:046B99']
            expected=bytearray(field(src,'DATA'))
            struct.pack_into('<I',expected,36,0)  # Remove static blade tint; native target effects are unchanged.
            assert field(element,'DATA')==expected and U32(expected,84)==1 and F32(expected,60)==(0,2,.5)[bit]
            assert U32(expected)&(1<<21) and fields(element,'SNDD')==fields(src,'SNDD')
        # Exercise the serialized condition graph, including a previously selected triple
        # followed by zero. This tests record logic, not the timing of Skyrim's effect queue.
        for prev in range(8):
            for mask in range(8):
                observed={rolls[b]['fid'] for b in range(3) if prev & (1<<b)}
                if U32(field(reset,'DATA'))&0x100:
                    observed.difference_update(r['fid'] for r in rolls if U32(field(r,'KWDA'))==roll_keyword)
                observed.update(rolls[b]['fid'] for b in range(3) if mask & (1<<b))
                def accepted(row):
                    checks=[c for c in gates(row) if c[1]==214 and c[4]==0]
                    return all((fid in observed)==bool(value) for _,_,value,fid,_ in checks)
                selected=[m for m,e in enumerate(slots[14:]) if accepted(byid[e['id']])]
                assert selected==[mask]
                assert [b for b,n in enumerate(native_ids) if accepted(byid[n])]==[b for b in range(3) if mask & (1<<b)]
        check(True, f'Rank {rank} keeps both speed ENCHs and direct weapon damage; all 64 previous/new mask pairs select identical damage and visual bits, with the original contact DATA, resistance, duration and two secondary AV weights')
        for souls in (0,20,40,100,115):
            mult = 1+.025*souls
            damage = 10*rank*mult
            samples.append(dict(rank=rank,souls=souls,neutralAttackSpeed=round(1+bonus*mult,5),damagePerElement=damage,
                                frostStaminaDamage=2*damage,shockMagickaDamage=.5*damage,
                                elementalSeconds=15*mult,battleSeconds=60*rank*mult))
    return samples


def verify_bce(game, winning, check):
    source=game/'kinggathcreations_bard.esm'
    if not source.is_file():
        return None
    bce=read_groups(source)
    def record(local):
        return bce[f'{source.name}:{local:06X}']
    for rank,local in enumerate((0x2250B,0x22AF7,0x22AF8),1):
        crystal=record(local)
        effect,=effects(crystal)
        test,=effect['conditions']
        assert (test[0],U16(test,8),F32(test,4),form(crystal,U32(test,12)),U32(test,20))==(0,214,1,'Skyrim.esm:02C56F',0)
        assert (effect['mag'],effect['duration'])==((15,20,25)[rank-1],15)
    check(True,'All three actual BCE haste crystals check the exact Skyrim carrier supplied at every Elemental Fury rank')
    recipient=record(0x25A2B)
    assert vmad(recipient)[0][0].lower()=='kgbard_absorbvitalityeffectscript'
    for local in (0x25A30,0x25A31,0x25A32):
        reward=record(local);effect,=effects(reward)
        assert U32(field(reward,'SPIT'),20)==0 and (effect['mag'],effect['duration'])==(2.5,30)
    drains=['Dawnguard.esm:'+n for n in ('008449','00844A','008448')]
    check(all(U32(field(winning[k],'DATA'),64)==4 for k in drains),
          'The actual BCE regeneration rewards target Self, while all three Dawnguard IDs used by its listener resolve to native Absorb effects')
    return dict(plugin=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                elementalFury='Skyrim.esm:02C56F',drainVitality=drains,rewardDelivery='Self')


def audit_secondary_values(variant, winning, shipped, check):
    # Read both the reachable effects (including inherited Bethesda records) and
    # every MGEF in the shipped ESP, including records retained for older saves.
    uses = {}
    rank_count = 0
    for master, ids in PLAYER_SHOUTS.items():
        for local_id in ids:
            shout = winning[f'{master}:{local_id}']
            for rank, slot in enumerate(fields(shout, 'SNAM'), 1):
                rank_count += 1
                voice = form(shout, U32(slot, 4))
                for key, info in trace(winning, [voice], include_actor_magic=True).items():
                    if info['type'] == 'MGEF':
                        uses.setdefault(key, {}).setdefault(shout['edid'], []).append(rank)

    owned = {key for key, row in shipped.items() if row['tag'] == 'MGEF'}
    audited = owned | uses.keys()
    configured, findings = 0, []
    for key in sorted(audited):
        row = winning[key]
        data = field(row, 'DATA')
        secondary = U32(data, 88)
        if secondary == 0xFFFFFFFF:  # ActorValue.None; zero is a valid actor value (Aggression).
            continue
        configured += 1
        if F32(data, 60) == 0:
            findings.append(dict(form=key, editorID=row['edid'], archetype=U32(data, 64),
                                 primaryAV=U32(data, 68), secondaryAV=secondary, weight=0,
                                 provider=row['file'], ranksByShout=uses.get(key, {})))

    aspect_key = 'Dragonborn.esm:01DF98'
    data = field(winning[aspect_key], 'DATA')
    fire_frost = (U32(data, 64), U32(data, 68), U32(data, 88), F32(data, 60))
    shout = winning['Dragonborn.esm:01DF92']
    aspect_slots = []
    for rank, word in enumerate(fields(shout, 'SNAM'), 1):
        voice = winning[form(shout, U32(word, 4))]
        for effect in effects(voice):
            if form(voice, effect['id']) == aspect_key:
                aspect_slots.append((rank, effect['mag'], effect['area'], effect['duration']))
    check(fire_frost == (5, 41, 43, 1.0) and aspect_slots == [(2, 25, 0, 300), (3, 25, 0, 300)],
          f'{variant}: Dragon Aspect words two and three grant 25 base fire and frost resistance for 300 seconds at equal weight')

    assert not findings, (variant, findings)
    check(True, f'{variant}: all {configured} assigned secondary actor values have nonzero weights')
    routes = {winning[k]['edid']: v for k, v in uses.items()}
    bursts = [f'YSMR_FuryChaos{element}{rank}' for element in ('Fire','Frost','Shock') for rank in (1,2,3)]
    check(rank_count == 81 and all(routes[name].get('ElementalFuryShout') == [1, 2, 3] for name in bursts)
          and all(name in routes for name in ('YSMR_FireBreathWallDamage', 'YSMR_FrostBreathWallDamage')),
          f'{variant}: audited all 81 shout ranks, including the hidden enchantment’s native contact damage and both material-impact wall effects')
    return dict(shouts=sum(map(len, PLAYER_SHOUTS.values())), wordSlots=rank_count, reachableEffects=len(uses),
                pluginEffects=len(owned), distinctEffectsAudited=len(audited), effectsWithSecondaryAV=configured,
                dragonAspect=dict(form=aspect_key, primaryAV=fire_frost[1], secondaryAV=fire_frost[2],
                                  weight=fire_frost[3], ranks=[{'rank': rank, 'magnitude': mag, 'seconds': dur}
                                                              for rank, mag, _, dur in aspect_slots]),
                zeroWeight=findings)


def audit_native(plugin, byid, named, check):
    game = Path(os.environ.get('YSMIR_GAME_DATA', 'D:/SteamLibrary/steamapps/common/Skyrim Special Edition/Data'))
    original = {}
    for master in MASTERS:
        original.update(read_groups(game/master))
    output = read_groups(plugin)
    winning = original | output
    # A record's master order includes the source file itself.
    owners = next(iter(output.values()))['masters']
    for row in byid.values():
        row['masters']=owners
        row['file']=plugin.name

    def key(fid):
        return f'{owners[fid>>24]}:{fid&0xffffff:06X}'

    def quantities(row):
        return [(e['mag'], e['area'], e['duration']) for e in effects(row)]

    def signature(row):
        def condition(value):
            raw = bytearray(value)
            refs = []
            # Normalize file-relative form indices while retaining the comparison, flags,
            # parameter position and run-on type, including OR and repeated effect slots.
            for offset in (12, 16, 24):
                n = U32(raw, offset)
                if 0 < n >> 24 < len(row['masters']) and n & 0xffffff:
                    refs.append((offset, form(row, n)))
                    raw[offset:offset+4] = bytes(4)
            return bytes(raw), refs
        return [(form(row,e['id']), e['mag'], e['area'], e['duration'], [condition(c) for c in e['conditions']])
                for e in effects(row)]

    changes = {0x13e07,0x2395a,0x2f7ba,0x32921,0x48ac9,0x5196a,0x7097b,0x7097c,0x7097d,
               0x7097e,0x7097f,0x2007cb6,0x2008a62,0x301df92,0x302ad09}
    effect_changes = {0x3f9ea, 0x5d16b, 0x70980}
    expected = {f'{m}:{i}' for m,ids in PLAYER_SHOUTS.items() for i in ids}
    inherited = ('03EA30','044255','0A44C0','0EA075','0FEAD2','046B85')
    check(all(f'Skyrim.esm:{fid}' in original and f'Skyrim.esm:{fid}' not in output for fid in inherited),
          'Six redundant spell and effect overrides are inherited from their actual load-order winners')
    shouts = {k:r for k,r in output.items() if r['tag']=='SHOU'}
    check(set(shouts)==expected, 'Exactly the 27 original player shouts, including all DLCs')
    roots, plain = set(), []
    for sk, shout in shouts.items():
        ow, nw = fields(original[sk],'SNAM'), fields(shout,'SNAM')
        assert len(ow)==len(nw)==3
        for i,(a,b) in enumerate(zip(ow,nw),1):
            assert form(original[sk],U32(a))==form(shout,U32(b))
            spell = form(shout,U32(b,4))
            roots.add(spell)
            assert form(original[sk],U32(a,4))==spell and F32(b,8)==5
            if shout['fid'] not in changes:
                old,new = original[spell],winning[spell]
                check(signature(old)==signature(new) and field(old,'SPIT')[:32]==field(new,'SPIT')[:32],
                      f'{shout["edid"]} word {i} retains native spell parameters, ordered effects and conditions')
        if shout['fid'] not in changes:
            plain.append(sk)
    assert len(roots)==76 and len(plain)==12
    check(all(not byid[shout['fid']]['flags']&0x80 for shout in shouts.values()), 'Five-second recovery is available for all 81 slots')

    def ranks(shout):
        return [byid[U32(v,4)] for v in fields(byid[shout],'SNAM')]

    freezes = {'Skyrim.esm:0A0366': (0x70980, (15, 30, 60)),
               'Dragonborn.esm:020E96': (0x5D16B, (15, 15, 15))}
    for effect_key, (shout_id, base_durations) in freezes.items():
        expected = describe(original[effect_key])
        actual = describe(output[effect_key])
        assert expected['archetype'] == 21  # Paralysis
        assert expected['scripts'].pop('VoiceIceFormScript') == {}
        assert set(expected['scripts']) == {'MagicDispelSpellOnHitScript', 'magiceffectshadersonendscript'}
        if effect_key == 'Dragonborn.esm:020E96':
            frost_set = named['YSMR_FrostBreathWall_MAGFrostIceStorm01ImpactSet']
            assert expected['impactSet'] == 'Skyrim.esm:049B64'
            expected['impactSet'] = form(frost_set, frost_set['fid'])
        del expected['provider'], actual['provider']
        for spell, duration in zip(ranks(shout_id), base_durations, strict=True):
            slot, = (e for e in effects(spell) if key(e['id']) == effect_key)
            assert slot['duration'] == duration
        check(actual == expected, actual['editor'] + ' keeps native paralysis, immunity, shaders and hit-dispel bindings at all three ranks. Frozen targets gain no extra magic resistance or armor')

    # Check gameplay fields and bound scripts of ordinary shouts, including quest markers
    # reached through a shared effect. Appearance and release audio have separate contracts.
    for sh in plain:
        for slot in fields(original[sh],'SNAM'):
            voice=original[form(original[sh],U32(slot,4))]
            for slot in effects(voice):
                k=form(voice,slot['id'])
                a,b=describe(original[k]),describe(winning[k])
                for col in ('archetype','actorValue','flags','school','skillUsage','associated','cast','delivery','perk',
                            'scriptAIScore','scriptAIDelay','conditions','explosion'):
                    assert a.get(col)==b.get(col),(k,col)
                if k not in freezes and k!='Dragonborn.esm:03CECD':
                    assert a.get('scripts')==b.get('scripts'),k
    check(True,'Direct gameplay fields match the official masters for both breaths, Ice Form and the nine ordinary voices, with dedicated checks for both freezes and Battle Fury')
    check(not any(tag in output for tag in ('Skyrim.esm:10D9F0','Skyrim.esm:10D9F1','Skyrim.esm:0E8281',
          'Dragonborn.esm:026480','Dawnguard.esm:00C73A')), 'Official shrines, Black Book rewards and scripted quest timers retain their owners')

    secondary_values = {'Skyrim': audit_secondary_values('Skyrim', winning, output, check)}

    power=entries(named['YSMR_DragonSoulPower'])
    eligible={key(U32(x)) for x in fields(named['YSMR_ShoutsFormListMagnitude'],'LNAM')}
    fixed={key(U32(x)) for x in fields(named['YSMR_FixedMagnitudeSpells'],'LNAM')}
    durations={key(U32(x)) for x in fields(named['YSMR_FixedDurationSpells'],'LNAM')}
    growth=[p for p in power if p['function']==14]
    check(len(power)==5 and len(growth)==2 and {p['entry'] for p in growth}=={29,30} and roots<=eligible and
          all(p['function']==14 and p['tabs']==3 and p['values'][0]==133 and math.isclose(p['values'][1],.025,rel_tol=1e-6) for p in growth),
          'All 76 voice spells are covered by the soul perk, with separate magnitude and duration exceptions')
    for p in growth:
        conditions=[(tab,U16(c,8),U32(c,12),F32(c,4),c[0]&1) for tab,c in p['conditions']]
        exc='YSMR_FixedMagnitudeSpells' if p['entry']==29 else 'YSMR_FixedDurationSpells'
        assert conditions==[(1,560,0x46b99,1,1),(1,372,named['YSMR_ShoutsFormListMagnitude']['fid'],1,0),
                            (1,372,named[exc]['fid'],0,0)]
    verify_breath_walls(original, output, named, eligible, fixed, durations, check)

    for i,voice in enumerate(ranks(0x7097b),1):
        old=original[key(voice['fid'])]
        es=effects(voice); vanilla=effects(old)
        assert len(es)==5 and signature(voice)[-1]==signature(old)[-1]
        for index,e in enumerate(es[:4]):
            region,color=divmod(index,2)
            m=byid[e['id']]; d=field(m,'DATA')
            location=original[form(old,vanilla[region]['id'])]
            assert (e['mag'],e['area'],e['duration'])==(0,vanilla[region]['area'],10*i)
            assert e['area']==(500,300)[region] and fields(m,'CTDA')==fields(location,'CTDA')
            assert U32(d,64)==19 and U32(d,32)==(0x146,0xdc209)[color] and vmad(m)==vmad(location)
            c,=e['conditions']
            assert (U16(c,8),c[0],F32(c,4),U32(c,12),U32(c,20))==(719,color<<5,0,0,0)
    check(True,'Each Aura Whisper rank has both original shaders at 500 outdoors and 300 indoors, with the native environment gate and original final effect')
    for voice in ranks(0x2395a):
        es=effects(voice); old=original[key(voice['fid'])]
        assert signature(voice)==signature(old) and len(es)==2
        fear=byid[es[0]['id']]; stock=original[key(fear['fid'])]
        assert field(fear,'DATA')==field(stock,'DATA')
        native=fields(stock,'CTDA'); actual=fields(fear,'CTDA')
        assert len(native)==5 and len(actual)==4*len(native)
        for index,rule in enumerate(native):
            left,caster,right,hostile=actual[4*index:4*index+4]
            assert left==right==bytes([rule[0]|1])+rule[1:]
            assert (caster[0],F32(caster,4),U16(caster,8),U32(caster,12),U32(caster,20))==(0,1,72,7,1)
            assert (hostile[0],F32(hostile,4),U16(hostile,8),U32(hostile,12),U32(hostile,20))==(0,1,719,0x14,0)
        # Evaluate the serialized AND-of-ORs for every combination, including overlapping types.
        for species in range(1<<len(native)):
            for player in (False,True):
                for enemy in (False,True):
                    values={(U16(rule,8),U32(rule,12)):bool(species & (1<<j)) for j,rule in enumerate(native)}
                    values.update({(72,7):player,(719,0x14):enemy})
                    groups=[]; passed=False
                    for c in actual:
                        passed |= values[U16(c,8),U32(c,12)]==F32(c,4)
                        if not c[0]&1:
                            groups.append(passed); passed=False
                    assert all(groups)==(species==0 or (player and enemy))
    check(True,'Dismay preserves both native spell entries and stagger; 384 target/caster cases restrict only the new eligible species to player enemies')
    for voice in ranks(0x7097e):
        assert signature(voice)==signature(original[key(voice['fid'])])
        primary=byid[effects(voice)[0]['id']]
        assert [U16(c,8) for c in fields(primary,'CTDA')]==[700]
        for e in effects(voice)[1:]:
            k=key(e['id'])
            assert describe(original[k])['scripts']==describe(winning[k])['scripts'] and fields(original[k],'CTDA')==fields(winning[k],'CTDA')
    check(True,'Kyne keeps its faction and detection branches')
    for n,voice in enumerate(ranks(0x7097c),1):
        assert signature(voice)[:2]==signature(original[key(voice['fid'])])
        debuff=effects(voice)[-1]
        assert (debuff['mag'],debuff['duration'])==(25,10*n) and U32(field(byid[debuff['id']],'DATA'),68)==44
    armor='Skyrim.esm:10319D'
    check(field(winning[armor],'DATA')==field(original[armor],'DATA') and
          fields(winning[armor],'CTDA')==fields(original[armor],'CTDA') and
          fields(winning[armor],'KWDA')==fields(original[armor],'KWDA'),
          'Marked for Death inherits the official armor calculation, stacking and recovery, adding only magic-resistance loss')
    fury_samples = verify_fury(original, byid, named, ranks, key, power, eligible, fixed, durations, check)
    haknir = [r for r in original.values() if r['tag']=='SPEL' and 'haknir' in r['edid'].lower() and any(form(r,e['id'])=='Skyrim.esm:02C56F' for e in effects(r))]
    check(bool(haknir) and all(form(r,r['fid']) not in output for r in haknir), 'Haknir retains his native speed spell and has no Elemental Fury rank marker to activate Chaos damage')
    cloak=named['YSMR_SprintCollision']
    contact=named['YSMR_SprintStaggerSpell']
    push=named['YSMR_SprintStagger']
    for voice in ranks(0x2f7ba):
        old=original[key(voice['fid'])]
        assert field(voice,'SPIT')==field(old,'SPIT') and signature(voice)[:1]==signature(old)
        assert signature(voice)[1:]==[(key(cloak['fid']),9,0,1,[])] and key(voice['fid']) in durations&fixed
    data=field(cloak,'DATA')
    check((U32(data,64),U32(data,80),U32(data,84),U32(data,8))==(35,1,0,contact['fid'])
          and not (U32(data)&0x600000) and not vmad(cloak) and not fields(cloak,'CTDA'),
          'All three official dashes directly apply the fixed nine-foot, one-second native self cloak')
    assert len(field(cloak,'SNDD'))==32 and (U32(data,92),U32(data,96))==(0x3027c30,0x302502b)
    original_contact=original['Dragonborn.esm:017734']
    check(field(contact,'SPIT')==field(original_contact,'SPIT') and signature(contact)==[(key(push['fid']),0,0,1,[])],
          'The concentrating Whirlwind Cloak contact spell carries only knockback, with no chance roll or health damage')
    native_push=original['Dragonborn.esm:029EC9']
    shield_push=original['Skyrim.esm:10CAAD']
    data=field(push,'DATA')
    assert [U32(data,i) for i in (64,68,72,76,80,84)]==[U32(field(native_push,'DATA'),i) for i in (64,68,72,76,80,84)]==[1,0xffffffff,0,0,2,2]
    assert U32(data)&1 and U32(data,8)==0 and key(contact['fid']) not in eligible
    assert vmad(push)==vmad(shield_push)==[('voicepusheffectscript',[('PushForce',3,10)])]
    assert 'Skyrim.esm:10CAAD' not in output and 'Dragonborn.esm:029EC9' not in output
    check(fields(push,'CTDA')==[c for c in fields(native_push,'CTDA') if U16(c,8)==719]
          and len(fields(push,'CTDA'))==1 and F32(field(push,'CTDA'),4)==1,
          'Karstaag supplies the hostile-recipient test and projectile-free delivery, Shield Charge supplies its native fixed-force script')
    for voice in ranks(0x13e07):
        assert signature(voice)==signature(original[key(voice['fid'])])
    check(vmad(byid[0x7f82f])[0][0]=='YSMR_VoicePush','Unrelenting Force retains immune-target and Black Book routes')
    for voice in ranks(0x2008a62):
        old=original[key(voice['fid'])]
        assert quantities(voice)==quantities(old)
        for e,o in zip(effects(voice),effects(old)):
            k=form(old,o['id'])
            if k.split(':')[1] in ('008448','008449','00844A'):
                m=byid[e['id']];d=field(m,'DATA')
                assert key(e['id'])==k and U32(d,64)==4 and U32(d,68)==U32(field(original[k],'DATA'),68)
                assert e['conditions']==o['conditions'] and fields(m,'CTDA')==fields(original[k],'CTDA')
            else: assert key(e['id'])==k and e['conditions']==o['conditions']
    drains = {f'Dawnguard.esm:{i:06X}' for i in (0x844A,0x8448,0x8449)}
    dragons = [r for r in original.values() if r['tag']=='SPEL' and r['edid'].startswith('DLC1VoiceDragonDrainVitality') and any(form(r,e['id']) in drains for e in effects(r))]
    check(len(dragons)==6 and all(signature(r)==signature(winning[form(r,r['fid'])]) for r in dragons),
          'The three BCE-observed Dawnguard IDs absorb directly for the player and all six dragon variants with original stagger, conditions and quantities')
    reference_name='Soul Tear Area Of Effect Vanilla Damage.esp'
    reference_path=Path(os.environ.get('YSMIR_SOUL_TEAR_PLUGIN', plugin.parent.parent/'inputs'/reference_name))
    if not reference_path.is_file(): reference_path=game/reference_name
    assert hashlib.sha256(reference_path.read_bytes()).hexdigest()=='6fec9ea24e93d3eae54a916d9b351bdf0d4fb8092950d2cc6dae3beb1ffd66f5'
    reference=read_groups(reference_path)
    names={0xaa01:'YSMR_SoulTearPiercing',0xfb02:'YSMR_SoulTearCommandLimit',
           0xfb03:'YSMR_SoulTearReanimate',0xfb04:'YSMR_SoulTearReanimateSpell'}
    def imported(row,fid):
        owner,local=form(row,fid).split(':')
        if owner==reference_path.name: return named[names[int(local,16)]]['fid']
        return owners.index(owner)<<24 | int(local,16)
    assert len(reference)==11
    for ref in reference.values():
        rec=byid[imported(ref,ref['fid'])]
        assert ref['tag']==rec['tag']
        if rec['tag']=='SPEL':
            assert field(ref,'SPIT')==field(rec,'SPIT') and fields(ref,'CTDA')==fields(rec,'CTDA')
            assert fields(ref,'EFIT')==fields(rec,'EFIT')
            assert [imported(ref,e['id']) for e in effects(ref)]==[e['id'] for e in effects(rec)]
        elif rec['tag']=='MGEF':
            vanilla=original['Dawnguard.esm:007CB4'] if rec['edid']==names[0xfb03] else original[key(rec['fid'])]
            expected_data=bytearray(field(ref,'DATA'))
            for offset in (72,136):
                link=U32(expected_data,offset)
                if link: struct.pack_into('<I',expected_data,offset,imported(ref,link))
            for offset in (96,100,132):
                expected_data[offset:offset+4]=field(vanilla,'DATA')[offset:offset+4]
            assert field(rec,'DATA')==expected_data
            for tag in ('KWDA','CTDA'): assert fields(rec,tag)==fields(ref,tag)
            expected_scripts=[(s,sorted((p,t,imported(ref,v) if t==1 else v) for p,t,v in ps)) for s,ps in vmad(ref)]
            assert [(s,sorted(ps)) for s,ps in vmad(rec)]==expected_scripts
            if rec['edid']==names[0xfb03]: assert fields(rec,'SNDD')==fields(vanilla,'SNDD')
        elif rec['tag']=='PROJ':
            vanilla=original['Dawnguard.esm:007CBB']
            d=bytearray(field(ref,'DATA')); d[44:52]=field(vanilla,'DATA')[44:52]
            assert field(rec,'DATA')==d and field(rec,'OBND')==field(ref,'OBND')
            for tag in ('MODL','MODT','NAM1'): assert fields(rec,tag)==fields(vanilla,tag)
        else:
            assert rec['tag']=='PERK' and entries(rec)==entries(ref)
    for fid in (0x2015714,0x201aa33):
        assert U32(field(winning[key(fid)],'DATA'),72)==U32(field(original[key(fid)],'DATA'),72)
    limit,=entries(named[names[0xfb02]])
    assert (limit['entry'],limit['function'],limit['values'],limit['conditions'])==(68,2,[100.0],[])
    assert key(named[names[0xfb04]]['fid']) in eligible and 'Dawnguard.esm:007CBA' not in eligible
    check(True,'All eleven records match the 300-damage Overpowered Soul Tear gameplay, including its private corpse cast and single +100 perk, with Dawnguard visual references')
    stock_damage=original['Skyrim.esm:0E4CB6']
    damage=named['YSMR_Shout_ShockDamageBoltStormAimed']
    beam=named['YSMR_StormLightningProjectile']
    stock_beam=original['Skyrim.esm:0E4CB5']
    for tag in {t for r in (beam,stock_beam) for t,_ in r['fields']} - {'EDID','MODL'}:
        assert fields(beam,tag)==fields(stock_beam,tag),tag
    assert field(beam,'MODL').rstrip(b'\0').decode().replace('\\','/')=='ysmir/storm/lightning.nif'
    for tag in ('SNDD','CTDA','VMAD','MDOB'):
        assert fields(damage,tag)==fields(stock_damage,tag)
    expected_data=bytearray(field(stock_damage,'DATA'))
    struct.pack_into('<I',expected_data,72,beam['fid'])
    assert field(damage,'DATA')==expected_data
    assert field(damage,'KWDA')==field(stock_damage,'KWDA')+struct.pack('<I',0x46b99)
    assert not any(k in output for k in ('Skyrim.esm:0E4CB5','Skyrim.esm:0E4CB6','Skyrim.esm:0EAFE3'))
    assert 'YSMR_StormStrikeExplosion' not in named
    insight_key = "Dragonborn.esm:01E7F0"
    insight = original[insight_key]
    reward_key, ability_key = "Dragonborn.esm:01E7F5", "Dragonborn.esm:01E7F4"
    assert not {insight_key, reward_key, ability_key}.intersection(output)
    assert insight["edid"] == "DLC2BlackBookCompanionsSafePerk"
    reward = original[reward_key]
    grant, = effects(reward)
    assert form(reward, grant["id"]) == ability_key
    ability = original[ability_key]
    assert form(ability, U32(field(ability, "DATA"), 136)) == insight_key
    magnitude, = [entry for entry in entries(insight) if entry.get("entry") == 29]
    assert magnitude["function"] == 3 and magnitude["values"] == [0.0]
    assert [(tab, c[0], U16(c,8), U32(c,12), F32(c,4)) for tab,c in magnitude["conditions"]] == [
        (1,1,560,0x46b99,1), (1,1,696,20,1), (2,0,513,0x14,0),
        (2,0,289,0,1), (2,1,71,0x5c84e,1), (2,1,453,0,1)]
    check(True, "Storm bolts retain MagicShout and the official Companion's Insight follower-in-combat damage multiplier")
    for i,voice in enumerate(ranks(0x7097d)):
        a,b=signature(voice),signature(original[key(voice['fid'])])
        assert key(voice['fid']) in fixed and key(voice['fid']) not in durations
        assert len(a)==3 and a[1:]==b[1:] and a[0][1:4]==(0,0,60*(i+1)) and a[0][4]==b[0][4]
        field_effect=winning[a[0][0]]
        assert field_effect['edid']=='YSMR_StormSearch'+str(i+1)
        assert vmad(field_effect)==[('YSMR_AncientDragonborn', [('StormArea',1,named['YSMR_StormSearchSpell'+str(i+1)]['fid']),
                    ('XMarker',1,0x3b),('StormSwitch',1,0x101dab)])]
        data=field(field_effect,'DATA')
        assert (U32(data,64),U32(data,80),U32(data,84))==(1,1,0)
        assert U32(data)&0x400000 and U32(field(field_effect,'KWDA'))==named['YSMR_StormSearchActive']['fid']
        assert [(U16(c,8),F32(c,4)) for c in fields(field_effect,'CTDA')]==[(300,0)]
        weather, stock_weather=winning[a[1][0]], original[b[1][0]]
        assert vmad(weather)==vmad(stock_weather)
        ambient, = [dict((n,v) for n,t,v in props) for script,props in vmad(weather) if script.lower()=='magicprojectilestormscript']
        assert ambient['SpellRef']==0xe4cb7 and ambient['PlacedTargetActivator']==0xb79ff
        assert ambient.get('bDontHitCaster',1) and 'magicsetweatherscript' in {n.lower() for n,p in vmad(weather)}
        for tag in ('DATA','KWDA','CTDA'):
            assert fields(weather,tag)==fields(stock_weather,tag)
        search = named['YSMR_StormSearchSpell'+str(i+1)]
        spit=field(search,'SPIT')
        assert (U32(spit,4),U32(spit,8),U32(spit,16),U32(spit,20))==(U32(field(original['Skyrim.esm:018609'],'SPIT'),4),0,1,0)
        slot, = effects(search)
        tracker, stock = byid[slot['id']], original[b[0][0]]
        assert tracker['edid']=='YSMR_StormContact'+str(i+1)
        assert (slot['area'],slot['mag'],slot['duration'])==(600,0,2) and key(search['fid']) in durations
        expected_data=bytearray(field(stock,'DATA'))
        struct.pack_into('<I',expected_data,0,(U32(expected_data) & ~1) | 0x10)
        for offset in (76,132):
            struct.pack_into('<I',expected_data,offset,0)
        assert field(tracker,'DATA')==expected_data
        (name,props),=vmad(stock)
        expected_props=[(k,t,0.05 if k=='fDelay' else 0.7 if k=='fStartDelayRand' else v) for k,t,v in props]
        (actual_name,actual_props),=vmad(tracker)
        assert actual_name==name=='magicProjectileStormScript'
        assert len(actual_props)==len(expected_props)
        assert all(k==j and t==u and (math.isclose(v,w,rel_tol=1e-6) if t==4 else v==w)
                   for (k,t,v),(j,u,w) in zip(actual_props,expected_props))
        target_rules = [bytearray(c) for c in fields(stock,'CTDA')]
        interior, = [c for c in target_rules if U16(c,8)==300]
        struct.pack_into('<I',interior,20,0)
        assert fields(tracker,'CTDA')[:-1]==target_rules and not fields(tracker,'SNDD')
        alive=fields(tracker,'CTDA')[-1]
        assert (alive[0],U16(alive,8),F32(alive,4),U32(alive,20))==(0,46,0,0)
        bolt=byid[(0xe4cb7,0xe98a2,0xe98a3)[i]]; hit,=effects(bolt);d=field(byid[hit['id']],'DATA')
        assert hit['mag']==(40,60,80)[i] and (U32(d,64),U32(d,68),U32(d,88),F32(d,60))==(5,24,25,.5)
        assert (hit['id'],U32(d,72),U32(d,76),U32(d,100))==(damage['fid'],beam['fid'],0xeafe3,0x25dab)
    check(True,'All three Storm Call ranks use the private beam mesh, fixed 600-foot acquisition, native sky strikes, original weather and the separate original random strike emitter')
    lure=byid[0x7430d];d=field(lure,'DATA')
    stock_voice=original[key(0x7430f)]
    check(d==field(original[key(0x7430d)],'DATA') and
          (U32(d,64),U32(d,84),U32(d,72),U32(d,76))==(43,4,0,0x7430e) and
          all(v['fid']==0x7430f and field(v,'SPIT')==field(stock_voice,'SPIT') and signature(v)==signature(stock_voice)
              for v in ranks(0x7097f)), 'All unpatched Throw Voice ranks use the complete original delivery and world effect')
    explosion=winning[key(0x7430e)]; marker=winning[key(0x6b51d)]
    check(key(0x7430e) not in output and key(0x6b51d) not in output and
          field(explosion,'MODL').rstrip(b'\0').lower()==b'magic\\throwvoiceimpact.nif' and
          U32(field(explosion,'DATA'),16)==marker['fid'] and vmad(marker)[0][0].lower()=='voiceobjectscript',
          'The stock ThrowVoiceImpact model creates the original speaking marker at the point of impact')
    ft_perks={
        0x923f9:'153CD 153CF 5312A 581F5 581F7 581FC 68BCC D799B 10FCF8 10FCF9 10FCFA',
        0x923fa:'581F5 581F8 581F9 79354 105F1F 105F19 79358 58F69 79374 79345 C1E91',
        0x923fb:'79374 58F6F 58F6C 107832 105F33 79349 52D51 52D52 CB407 3AF9E C5C07'}
    memories={0x923f9:0xcda00,0x923fa:0xcd9f7,0x923fb:0xcda01}
    def check_actor(actor, source, perks, root):
        config=bytearray(field(source,'ACBS'))
        if root:
            assert not U32(config)&128 and not fields(source,'TPLT')
            struct.pack_into('<3H',config,8,150,150,150)
        else:
            assert U16(config,18)&0x0a==2  # Use Stats, own spell/perk list.
        assert field(actor,'ACBS')==config
        assert [(U32(v),v[4]) for v in fields(actor,'PRKR')]==[(int(p,16),1) for p in perks.split()]
        # The master stores localized string IDs; Mutagen normalizes face float precision.
        ignored={'FULL','SHRT','ACBS','PRKR','PRKZ','QNAM','NAM9'}
        for tag in {t for t,_ in actor['fields']+source['fields']}-ignored:
            assert fields(actor,tag)==fields(source,tag),(actor['edid'],tag)
        for tag in ('QNAM','NAM9'):
            assert len(fields(actor,tag))==len(fields(source,tag))
            for old,new in zip(fields(source,tag),fields(actor,tag)):
                assert len(old)==len(new) and all(abs(F32(old,i)-F32(new,i))<1e-6 for i in range(0,len(old),4))

    for summon, perks in ft_perks.items():
        base=U32(field(original[key(summon)],'TPLT'))
        for actor_id in (summon,memories[summon],base):
            actor,source=byid[actor_id],original[key(actor_id)]
            check_actor(actor,source,perks,actor_id==base)
            if actor_id!=base: assert U32(field(actor,'TPLT'))==base
        legacy=named['YSMR_Valor_'+byid[base]['edid']]
        assert field(legacy,'ACBS')==field(byid[base],'ACBS') and not fields(legacy,'PRKR')
        check(True,byid[base]['edid']+' shares level 150, native attributes and 11 distinct FT perks across all three appearances; scene-specific lists and flags are preserved')
    check(not any(key(i) in output for i in (0x36193,0x44241,0x46ef2)),
          'The time-wound quest, its battle scene and the Sovngarde finale remain owned by the game')
    build=json.loads((plugin.parents[1]/'reports/build.json').read_bytes())
    ussep_hash=build['ussepPatchSHA256']
    ussep_patch=None
    if ussep_hash:
        patch=plugin.parent/'USSEP'/'Ysmir - USSEP Patch.esp'
        assert hashlib.sha256(patch.read_bytes()).hexdigest()==ussep_hash.lower()
        header,*rows=read_records(patch)
        forwarded={r['fid']:r for r in rows}
        masters=[m.rstrip(b'\0').decode() for m in fields(header,'MAST')]
        check(header['flags'] & 0x200 and masters==['Skyrim.esm','Unofficial Skyrim Special Edition Patch.esp',plugin.name],
              'The ESL-flagged USSEP patch loads after both USSEP and Ysmir')
        bases={U32(field(byid[h],'TPLT')):perks for h,perks in ft_perks.items()}
        check(len(rows)==3 and set(forwarded)==set(bases) and all(r['tag']=='NPC_' for r in rows),
              'The USSEP patch contains exactly the three Skyrim Sovngarde NPC overrides and owns no new forms')
        ussep=Path(os.environ.get('YSMIR_USSEP_PLUGIN',game/'Unofficial Skyrim Special Edition Patch.esp'))
        source_hash=next(i['sha256'] for i in build['inputs'] if i['name'].lower()==ussep.name.lower())
        assert hashlib.sha256(ussep.read_bytes()).hexdigest()==source_hash.lower()
        sources=read_groups(ussep)
        merged = output | read_groups(patch)
        secondary_values['USSEP'] = audit_secondary_values('USSEP', original | sources | merged, merged, check)
        for actor_id,perks in bases.items():
            actor,source=forwarded[actor_id],sources[key(actor_id)]
            check_actor(actor,source,perks,True)
            assert all(fields(actor,t)==fields(source,t) for t in ('FULL','SHRT'))
            assert {s.lower() for s,_ in vmad(actor)}=={'defaultblockactivation','uskp_blockpickpocketing'}
        check(True,'All three patched heroes retain their USSEP records and both pickpocket protection script bindings with Ysmir levels and perks')
        ussep_patch=dict(file=patch.name, sha256=ussep_hash.lower(), masters=masters,
                         overrides=[key(i) for i in sorted(bases)], newRecords=0)
    for i,voice in enumerate(ranks(0x48ac9),1):
        outer,=effects(voice);relay=byid[outer['id']];inner=named[f'YSMR_SlowTimeWorldSpell{i}']
        props=vmad(relay)[0][1]; w=effects(inner)[0]
        assert U32(field(inner,'SPIT'),8)==11 and U32(field(inner,'SPIT'),4)==1
        assert props==[('AimAtTargets',5,0),('CastSpellName',1,inner['fid'])] and U16(field(relay,'CTDA'),8)==448
        assert U32(field(relay,'DATA'),136)==named['YSMR_SlowTimePlayerClock']['fid'] and key(inner['fid']) in fixed&eligible
        assert outer['duration']==w['duration']==4*(1+i) and math.isclose(w['mag'],(.3,.2,.1)[i-1],rel_tol=1e-6)
        world=byid[w['id']]
        assert U32(field(world,'DATA'),64)==U32(field(original['Skyrim.esm:048ACD'],'DATA'),64)
        assert describe(winning[key(world['fid'])])['scripts']==describe(original['Skyrim.esm:048ACD'])['scripts']
    clock,=entries(named['YSMR_SlowTimePlayerClock'])
    check((clock['entry'],clock['function'],clock['tabs'],clock['values'],clock['conditions'])==(70,1,2,[1],[]),
          'Slow Time matches Slow Time Edit: temporary unconditional 1.0 player clock precedes the world Voice cast')
    head=entries(byid[0x301df9b]);base_head=entries(original['Dragonborn.esm:01DF9B'])
    assert len(head)==len(base_head)+1 and [p['entry'] for p in head[:-1]]==[p['entry'] for p in base_head]
    combat=byid[head[-1]['ability']];trigger=byid[effects(combat)[0]['id']]
    summon=byid[vmad(trigger)[0][1][0][2]];summon_effect=byid[effects(summon)[0]['id']]
    actor=byid[U32(field(summon_effect,'DATA'),8)]
    assert vmad(trigger)==[('YSMR_AncientDragonborn',[('YSMR_DragonAspectSummon',1,summon['fid'])])]
    assert U16(field(actor,'ACBS'),8)==100 and not U32(field(actor,'ACBS'))&128
    assert [U16(c,8) for c in effects(combat)[0]['conditions']]==[289,214,72]
    slow_bonus=next(p for p in head[:-1] if any(U32(c,12)==0x48ad0 for _,c in p['conditions']))
    assert slow_bonus['values']==[1.5] and {U32(c,12) for _,c in slow_bonus['conditions']}==(
        {0x48ad0,0x48ad1,0x48ad2}|{named[f'YSMR_SlowTimeWorldSpell{i}']['fid'] for i in (1,2,3)})
    assert effects(summon)[0]['duration']==20
    for voice in ranks(0x301df92)[1:]:
        names={s.lower() for s,_ in vmad(byid[effects(voice)[0]['id']])}
        assert names=={'magicplayeffectshaderonhitscript','dlc2dragonbornaspectartscript'}
        assert U32(field(byid[effects(voice)[-1]['id']],'DATA'),68)==44
        assert any(e['id']==0x301df98 for e in effects(voice))
    assert [(p['entry'],p['values']) for p in entries(byid[0x301df8f])]==[(35,[1.25]),(29,[1.25])]
    recovery=named['YSMR_DragonAspectRecovery']
    assert key(recovery['fid']) in fixed&eligible and math.isclose(effects(recovery)[0]['mag'],.2,rel_tol=1e-6)
    check(True,'Dragon Aspect keeps elemental defenses, armor, native shouts/perks and fixed 20% cooldown; adds the two schools, magic resistance and FT combat summon')
    legacy = named['YSMR_BattleFurySoulBuff']
    check(vmad(byid[0x303cecd])[0][0]=='YSMR_BattleFury' and key(legacy['fid']) in eligible and
          quantities(legacy)==quantities(original['Dragonborn.esm:03CECF']),
          'The former Battle Fury delivery and its properties still resolve for existing saves')
    decompiled=plugin.parent.parent/'verify-decompiled'
    pex=(decompiled/'YSMR_ShoutCooldown.psc').read_text().lower()
    official_timer=(plugin.parent.parent/'inputs/quest-interface/dlc1vqdragonscript.psc').read_text().lower()
    check('registerforsingleupdategametime(fsummontime)' in official_timer and
          'fsummontime = 1.0' in official_timer and 'durnehviirquest.fsummontime = 1.0 + 0.025' in pex and
          'akspell == durnehviirshout || akspell == durnehviirspell' in pex and
          'registerforsingleupdategametime' not in pex,
          'Durnehviir scales the official one-game-hour quest timer once per summon without replacing its scene, teaching or departure')
    movement=(decompiled/'YSMR_VoicePush.psc').read_text().lower()
    relay=(decompiled/'YSMR_AncientDragonborn.psc').read_text().lower()
    assert all(t in relay for t in ('ysmr_dragonaspectsummon.cast(aktarget','aktarget.dispelspell(ysmr_dragonaspectsummon)',
               'aktarget.placeatme(xmarker','stormcaster = akcaster','stormswitch.getvalue()','origincell.isattached()',
               'stormarea.remotecast(anchor, stormcaster, anchor)','anchor == origin','origin = none','anchor.delete()'))
    assert relay.count('utility.randomfloat(3.0, 6.0)')==2 and relay.count('placeatme(')==1
    assert 'unregisterforupdate' not in relay.split('event oneffectfinish(',1)[1]
    check(all(t not in pex+movement for t in ('sprintpath','sprinttracker','beginsprint','registerforsingleupdate',
              'event onupdate','getposition','utility.wait','placeatme','getheadingangle','crosshair','getcombattarget')),
          'The compiled player alias and shout push script contain no movement sampling, marker spawning or target polling')
    load=pex.split('event onplayerloadgame()',1)[1].split('endevent',1)[0]
    check(load.count('unregisterforanimationevent(')==7 and 'unregisterforupdate()' in load
          and 'legacysprinteventscleared' in load and all('registerforanimationevent(' not in line
              for line in pex.splitlines() if 'unregisterforanimationevent(' not in line),
          'An upgraded player alias releases the previous seven animation registrations and pending update on load')
    shared={'Skyrim.esm:10EA48':11,'Skyrim.esm:10EA47':3,'Skyrim.esm:10F0FC':3}
    shared_users={k:form(r,U32(field(r,'MDOB'))) for k,r in original.items() if r['tag']=='SHOU' and fields(r,'MDOB')}
    for model,count in shared.items():
        assert list(shared_users.values()).count(model)==count
        for k,display in shared_users.items():
            if display==model and k not in shouts:
                assert form(winning[k],U32(field(winning[k],'MDOB')))==model
    check(True,'All 17 original shared-model shout links are accounted for, including the inherited NPC variants')
    ordinary = [k for k in plain if shouts[k]['fid'] not in effect_changes]
    return dict(officialMasters=len(MASTERS),wordSlots=81,uniqueVoiceSpells=len(roots),ordinaryShouts=ordinary,
                selectedShouts=len(changes | effect_changes),furySamples=fury_samples,secondaryActorValues=secondary_values,
                bce=verify_bce(game,winning,check),ussepPatch=ussep_patch), winning
