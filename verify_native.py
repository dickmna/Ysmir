"""Compare the delivered player voices to the winning official game records."""
import math
import os
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from audit_vanilla_flow import MASTERS, PLAYER_SHOUTS, describe as trace_record, form, read_groups, trace
from verify import U16, U32, F32, effects, entries, field, fields, read_records, vmad

sys.path.insert(0,str(Path(__file__).parent/'patches/bce-shout-models'))
from archive import Archive


def describe(row):
    return trace_record(row)[0]


def verify_miraak_souls(original, output, named, eligible, fixed, durations, check):
    template = 'Dragonborn.esm:017F7D'
    boss = 'Dragonborn.esm:01FB98'
    counter = 'Dragonborn.esm:0200E0'
    perk = named['YSMR_DragonSoulPower']
    ability = named['YSMR_MiraakDragonSouls']
    reserve = named['YSMR_MiraakSoulReserve']
    sync = named['YSMR_MiraakSoulSync']
    for tag, addition in (('PRKR', perk), ('SPLO', ability)):
        new_key = form(addition, addition['fid'])
        recipients = set()
        for key, row in output.items():
            if row['tag'] == 'NPC_' and any(form(row, U32(v)) == new_key for v in fields(row, tag)):
                recipients.add(key)
        assert recipients == {template, boss}
        for key in recipients:
            row, stock = output[key], original[key]
            assert not U16(field(stock, 'ACBS'), 18) & 8
            old = [(form(stock, U32(v)), v[4:]) for v in fields(stock, tag)]
            current = [(form(row, U32(v)), v[4:]) for v in fields(row, tag)]
            assert current[:-1] == old and current[-1][0] == new_key
            if tag == 'PRKR':
                assert current[-1][1][0] == 1
    for suffix in ('017936', '017938', '017F81', '0200D9'):
        key = 'Dragonborn.esm:' + suffix
        row = original[key]
        assert key not in output and form(row, U32(field(row, 'TPLT'))) == template
        assert U16(field(row, 'ACBS'), 18) & 8
    check(True, 'Only the Miraak template and summit boss gain the shared perk and soul ability directly; all four gameplay projections inherit them')

    spit = field(ability, 'SPIT')
    assert (U32(spit, 8), U32(spit, 16), U32(spit, 20)) == (4, 0, 0)
    bonus, update = effects(ability)
    assert bonus == dict(id=reserve['fid'], mag=3, area=0, duration=0, conditions=[])
    data = field(reserve, 'DATA')
    assert U32(data) & 2 and (U32(data, 64), U32(data, 68)) == (0, 133)
    assert update['id'] == sync['fid'] and update['mag'] == update['area'] == update['duration'] == 0
    condition, = update['conditions']
    assert (condition[0], form(ability, U32(condition, 4)), U16(condition, 8),
            U32(condition, 12), U32(condition, 20)) == (0x24, counter, 277, 133, 0)
    (script, [(prop, kind, value)]), = vmad(sync)
    assert (script, prop, kind, form(sync, value)) == ('YSMR_VoicePush', 'MiraakStolenSouls', 1, counter)
    assert original[counter]['edid'] == 'DLC2SoulStealCount'
    check(not ({counter, 'Dragonborn.esm:0200D8', 'Dragonborn.esm:0179D7'} & output.keys()),
          'A recoverable three-soul reserve is added to the base value mirrored from the official net counter without editing either Dragonborn quest')

    combat = {'Dragonborn.esm:03D2AD', 'Dragonborn.esm:03D5B2'}
    command = 'Dragonborn.esm:034813'
    push = output['Skyrim.esm:07F82F']
    assert ('SoulPower', 1, perk['fid']) in dict(vmad(push))['YSMR_VoicePush']
    check(combat <= eligible and not combat & (fixed | durations) and command in fixed & durations,
          "Miraak's third Cyclone word and Dragon Aspect scale, Unrelenting Force reads the caster's perk, and the staged soul command keeps its magnitude and timing")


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


# Keys are the three permanent Sovngarde actors, not the temporary summons.
VALOR_GEAR = {
    0x44236: (0xEA537, [(0x13955, 1), (0x68C57, 1), (0x68C7B, 1), (0xEAFDF, 30)]),
    0x44237: (0x39F20, []),
    0x44238: (0xEA537, [(0x68C79, 1)]),
}


def valor_gear(actor):
    outfit, = fields(actor, 'DOFT')
    items = sorted(struct.unpack('<Ii', b) for b in fields(actor, 'CNTO'))
    assert fields(actor, 'COCT') == ([struct.pack('<I', len(items))] if items else [])
    assert not fields(actor, 'COED') and not fields(actor, 'SOFT')
    return U32(outfit), items


def verify_valor_equipment(rows, memories, variant, check):
    for summon, memory in memories.items():
        called, vision = rows[summon], rows[memory]
        base = U32(field(vision, 'TPLT'))
        assert base == U32(field(called, 'TPLT'))
        story = rows[base]
        assert not fields(story, 'TPLT')
        assert not U16(field(called, 'ACBS'), 18) & 0x100
        assert U16(field(vision, 'ACBS'), 18) & 0x100
        for actor in (called, story, vision):
            owner = rows[U32(field(actor, 'TPLT'))] if U16(field(actor, 'ACBS'), 18) & 0x100 else actor
            assert valor_gear(owner) == valor_gear(actor) == VALOR_GEAR[base], actor['edid']
        check(True, f"{variant}: {story['edid']} has matching equipment in the summon, Sovngarde and vision")


def verify_valor_scenes(resolve):
    """Check quest aliases and the specific scene actions that direct the heroes."""
    heroes = ('Gormlaith', 'Felldir', 'Hakon')
    bases = (0x44236, 0x44237, 0x44238)
    for quest, first, actors in ((0x36193, 58, (0xCD9F7, 0xCDA00, 0xCDA01)),
                                 (0x46EF1, 5, bases), (0x46EF2, 0, bases)):
        names, ids = {}, {}
        alias = None
        for tag, data in resolve(quest)['fields']:
            if tag == 'ALST': alias = U32(data)
            if tag == 'ALED': alias = None
            if alias is None: continue
            if tag == 'ALID': names[alias] = data.rstrip(b'\0').decode()
            if tag == 'ALUA': ids[alias] = U32(data)
        if quest == 0x36193: assert names[57] == 'AncientAlduin'
        for alias, (hero, fid) in enumerate(zip(heroes, actors), first):
            assert (names[alias], ids[alias]) == (hero, fid)

    actions = {
        0x44241: [(i, 33, 33, 0x7A0E1) for i in (58, 59, 60)] + [
            (59, 40, 40, 0x100081), (58, 45, 45, 0x10D4BB), (57, 45, 45, 0xFF529),
            (59, 48, 49, 0xFA17D), (59, 50, 57, 0xC64FF), (59, 58, 61, 0xCAF8E)],
        0x503B2: [(i, phase, phase, pack) for phase in (11, 17, 24)
                  for i, pack in enumerate((0x9822F, 0x98233, 0x98234))],
    }
    forced = {0x7A0E1: 0x44250, 0x100081: 0x5D16B,
              0x9822F: 0x3CD34, 0x98233: 0x3CD34, 0x98234: 0x3CD34}
    result = []
    for fid, expected in actions.items():
        scene = resolve(fid)
        rows = scene['fields']
        actual = []
        for i, (tag, data) in enumerate(rows):
            if tag != 'PNAM' or len(data) != 4 or i < 4: continue
            if [t for t, _ in rows[i-4:i]] != ['ALID','INAM','SNAM','ENAM']: continue
            actual.append((U32(rows[i-4][1]), U32(rows[i-2][1]), U32(rows[i-1][1]), U32(data)))
        for alias, start, end, pack in expected:
            assert actual.count((alias, start, end, pack)) == 1, (scene['edid'], alias, pack)
            package = resolve(pack)
            assert package['tag'] == 'PACK' and U32(field(package,'PKDT')) & 0x100000
            shout = None
            if pack in forced:
                targets = [U32(b,4) for b in fields(package,'PTDA') if len(b)>=8 and U32(b)==1]
                assert targets == [forced[pack]]
                power = resolve(forced[pack])
                assert power['tag'] == 'SHOU'
                shout = power['edid']
            result.append(dict(scene=scene['edid'], sceneProvider=scene['file'], alias=alias,
                               phases=[start,end], package=package['edid'], provider=package['file'], shout=shout))
    return result


def verify_valor_glow(game, winning, byid, named, ranks, check):
    arrival = named['YSMR_SummonCallOfValorTargetFX']
    assert field(arrival, 'MODL').rstrip(b'\0').lower() == b'ysmir\\resources\\callofvalortargetfx.nif'
    for voice, hero in zip(ranks(0x5196A), (0x923FA, 0x923F9, 0x923FB), strict=True):
        summon, = effects(voice)
        data = field(byid[summon['id']], 'DATA')
        assert (U32(data, 8), U32(data, 96), summon['duration']) == (hero, arrival['fid'], 60)
        spells = [U32(v) for v in fields(byid[hero], 'SPLO')]
        assert spells.count(0x10B2DE) == 1 and 0xA98FA not in spells
    check(True, 'All three Call of Valor ranks keep their arrival art and summon heroes with the Sovngarde glow in place of ghost transparency')
    if os.environ.get('YSMIR_FT_PLUGIN'):
        verify_valor_ft(Path(os.environ['YSMIR_FT_PLUGIN']), arrival, byid, check)
    ability = winning['Skyrim.esm:10B2DE']
    assert U32(field(ability,'SPIT'),8) == 4
    glow, = effects(ability)
    assert glow['id'] == 0x10B2DA and not glow['conditions']
    visual = read_groups(game/'Skyrim.esm', types={'RFCT','ARTO','EFSH'})
    assert U32(field(visual['Skyrim.esm:10B2DC'], 'DATA')) == 0x10B2DB
    mesh = field(visual['Skyrim.esm:10B2DB'], 'MODL').rstrip(b'\0').decode()
    sparks = field(visual['Skyrim.esm:10B2DF'], 'ICO2').rstrip(b'\0').decode()
    assert Archive(game/'Skyrim - Meshes0.bsa').read('meshes/'+mesh).startswith(b'Gamebryo')
    assert Archive(game/'Skyrim - Textures5.bsa').read('textures/'+sparks).startswith(b'DDS ')
    assert Archive(game/'Skyrim - Misc.bsa').read('scripts/fxsovengardescript.pex').startswith(b'\xfaW\xc0\xde')
    check(True, 'The native Sovngarde ability resolves to the original script, glow mesh and spark texture')


def verify_valor_ft(source, arrival, byid, check):
    ft = read_groups(source, types={'NPC_', 'MGEF', 'ARTO'})
    for fid in (*VALOR_GEAR, 0x923F9, 0x923FA, 0x923FB, 0xCDA00, 0xCD9F7, 0xCDA01):
        reference = ft[f'Skyrim.esm:{fid:06X}']
        assert valor_gear(byid[fid]) == valor_gear(reference), reference['edid']
    check(True, 'Outfits, carried items and counts match all nine Forceful Tongue hero records')
    for effect in (0x51963, 0x51965, 0x51966):
        ref = ft[f'Skyrim.esm:{effect:06X}']
        data = field(ref, 'DATA')
        # Cost and local art IDs differ. All visual slots and flags must agree.
        actual = field(byid[effect], 'DATA')
        assert data[:4] + data[8:96] + data[100:] == actual[:4] + actual[8:96] + actual[100:]
        hero = ft[form(ref, U32(data,8))]
        base = ft[form(hero, U32(field(hero, 'TPLT')))]
        for actor in (hero, base):
            spells = [U32(v) for v in fields(actor,'SPLO')]
            assert 0x10B2DE in spells and 0xA98FA not in spells
        called = byid[hero['fid']]
        # Compare against the actual FT summon, not a similarly named story NPC.
        expected = [U32(v) for v in fields(hero, 'SPLO')]
        if hero['fid'] == 0x923F9:
            expected = [k for k in expected if k not in {0x7E8E5,0x7E8E4,0x7A82B,0xCDB70}]
        if hero['fid'] == 0x923FB:
            expected = [{0x2F7BA:0x3F9EA, 0x32921:0x2395A}.get(k,k) for k in expected]
        assert [U32(v) for v in fields(called,'SPLO')] == expected
        assert field(called,'DNAM')[:36] == field(hero,'DNAM')[:36]
        assert fields(called,'CNAM') == fields(hero,'CNAM')
        assert fields(called,'ZNAM') == fields(hero,'ZNAM')
        assert sorted(fields(called,'PRKR')) == sorted(fields(hero,'PRKR'))
        check(True, called['edid']+' matches FT skills, class, combat style, perk ranks and combat loadout after the Felldir and Hakon adjustments')
        art = ft[form(ref, U32(data,96))]
        assert art['edid'] == 'FT_SummonCallOfValorTargetFX'
        assert field(art,'DNAM') == field(arrival,'DNAM')
    bsa = Archive(source.with_suffix('.bsa'))
    package = Path(__file__).parent/'package'
    model = bsa.read('meshes/' + field(art, 'MODL').rstrip(b'\0').decode())
    installed = (package/'meshes'/field(arrival, 'MODL').rstrip(b'\0').decode().replace('\\','/')).read_bytes()
    assert installed == re.sub(br'forceful tongue', lambda _: br'ysmir\resources', model, flags=re.I)
    for suffix in ('Burst','Bright','Depth','Edge'):
        name = 'GradSummonCallOfValor' + suffix + '.dds'
        assert b'ysmir\\resources\\' + name.encode() in installed
        assert (package/'textures/ysmir/resources'/name).read_bytes() == bsa.read('textures/forceful tongue/' + name)
    check(True, 'FT reference confirms three summon effects, Sovngarde ability, golden arrival model and all four color gradients')


def check_glow_properties(winning):
    (script, props), = vmad(winning['Skyrim.esm:10B2DA'])
    assert script == 'FXSovengardeSCRIPT'
    assert sorted(props) == [('FXSovengardeGlowEffect', 1, 0x10B2DC), ('SovengardeFXS', 1, 0x10B2DF)]


def verify_fury_presentation(game, original, byid, named, ranks, check):
    # Check the spell's actual ordered effects. The carrier is also used alone
    # by DLC2dunHaknirBuff, so a descriptor on that record alone proves little.
    carrier = byid[0x2C56F]
    legacy = original['Skyrim.esm:02C56F']
    thunder = named['YSMR_SFX_UnrelentingForceB']
    assert field(legacy, 'SNDD') == struct.pack('<4I', 3, 0xA28C4, 5, 0xA0F53)
    assert fields(carrier, 'SNDD') == [struct.pack('<4I', 3, 0xA28C4, 5, thunder['fid'])]
    stock = read_groups(game/'Skyrim.esm', types={'SNDR'})['Skyrim.esm:0A0F53']
    def mix(row):
        return [(k,v) for k,v in row['fields'] if k not in ('EDID','ANAM')]
    def sample(row):
        path, = fields(row,'ANAM')
        return path.rstrip(b'\0').decode().replace('\\','/').lower().removeprefix('data/')
    stock_audio = Archive(game/'Skyrim - Sounds.bsa').read(sample(stock))
    check(mix(thunder) == mix(stock) and
          (Path(__file__).parent/'package'/sample(thunder)).read_bytes() == stock_audio,
          'Elemental Fury OnHit mix and WAV match Skyrim.esm and Skyrim - Sounds.bsa exactly')
    assert U32(field(carrier, 'DATA'), 132) == 0x440D4
    assert original['Skyrim.esm:0440D4']['edid'] == 'MAGShoutSprint03'
    assert U32(field(carrier, 'DATA'), 96) == 0  # one self burst per cast
    for rank, voice in enumerate(ranks(0x32921), 1):
        lead, speed = [byid[e['id']] for e in effects(voice)]
        old = named['YSMR_Elemental_VoiceElementalFury'+str(rank)]
        assert lead['edid'] == f'YSMR_FuryRank{rank}' and speed is carrier
        assert fields(lead, 'SNDD') == [struct.pack('<II', 3, 0xA28C4)]
        assert U32(field(lead, 'DATA'), 132) == U32(field(legacy, 'DATA'), 132) == 0x440D4
        assert U32(field(lead, 'DATA'), 96) == U32(field(old, 'DATA'), 96) == 0x7534B
        assert [(phase, fid) for eff in (lead, speed) for raw in fields(eff, 'SNDD')
                for phase, fid in struct.iter_unpack('<II', raw) if phase == 5] == [(5, thunder['fid'])]
        check(True, f'Elemental Fury rank {rank} has its release, screen modifier and burst on the first effect and exactly one OnHit thunder')

    refs = {}
    for master in MASTERS:
        refs.update(read_groups(game/master, types={'ARTO', 'EFSH', 'SOUN'}))
    assert refs['Skyrim.esm:07534B']['edid'] == 'ShoutSelfAreaEffect01'
    enchant = byid[U32(field(carrier, 'DATA'), 8)]
    hit = byid[effects(enchant)[0]['id']]
    assert enchant['fid'] == 0x2C594 and hit['fid'] == 0x2C593
    for effect in (carrier, hit):
        data = field(effect, 'DATA')
        assert U32(data, 116) == 0  # the hand models supply the wind geometry
        shader_id = U32(data, 36)
        assert shader_id == 0x510D3
        shader = refs[form(effect, shader_id)]
        ambient = refs[form(shader, U32(field(shader, 'DATA'), 308))]
        assert ambient['edid'] == 'MAGShoutElementalFuryEnchantmentLP'
        assert form(ambient, U32(field(ambient, 'SDSC'))) == 'Skyrim.esm:05A6F6'
        check(True, effect['edid']+' keeps the native wind loop shader without a second wind model')


def verify_fury(game, original, byid, named, ranks, key, power, eligible, fixed, durations, check):
    verify_fury_presentation(game, original, byid, named, ranks, check)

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
    cost = bytearray(field(native, 'ENIT'))
    struct.pack_into('<II', cost, 0, 0, U32(cost,4) | 1)
    assert field(enchant, 'ENIT') == cost and U32(cost,12) == 0
    check(True, 'Elemental Fury uses an explicit zero cost and zero charge with auto-calculation disabled')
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
    assert set(life) == {'Signals','ArtByMask','RankKeyword'}
    assert life['RankKeyword'] == named['YSMR_FuryRankKeyword']
    expected_models = [[label+side for side in ('R','L')] for label in masks]
    # The loose strip is only a burst. Both elements must be available to
    # the inner spiral when the outer controller has stopped emitting.
    first = {'FrostFire':'Frost', 'FrostShock':'Shock', 'FireShock':'Shock'}
    second = {'FrostFire':'Fire', 'FrostShock':'Frost', 'FireShock':'Fire'}
    from models import Nif, Shader
    wind=Nif(Archive(game/'Skyrim - Meshes1.bsa').read('meshes/magic/elemetalfuryenchaddon01.nif'))
    assert wind.indices('BSEffectShaderProperty')==[76,96] and wind.indices('BSPSysSimpleColorModifier')==[82,102]
    assert wind.indices('NiPSysMeshEmitter')==[80,100]
    assert F32(wind.blocks[92],64)>4.02 and F32(wind.blocks[23],76)==0
    assert [F32(wind.blocks[j],k) for j in (44,48) for k in (12,28)]==[0.,0.,15.,15.]
    folder=Path(__file__).parent/'package/textures/ysmir/fury'
    for pair in first:
        a,b,combined=((folder/(name+'.dds')).read_bytes() for name in (first[pair],second[pair],pair))
        assert a[:148]==b[:148]==combined[:148] and U32(combined,128)==98
        offset=148
        for width in (1024,512,256,128,64,32,16,8):
            middle=offset+width*width//2
            end=offset+width*width
            assert combined[offset:middle]==a[offset:middle] and combined[middle:end]==b[middle:end]
            assert a[offset:end]!=b[offset:end]
            offset=end
        assert combined[offset:]==a[offset:] and len(combined)==offset+48
    check(True,'All three mixed atlases supply both elements in the looping strip and have intact BC7 mip chains')
    for label, models, state_id, sig_id, art_list_id in zip(
            masks, expected_models, display_states, members(life['Signals']), members(life['ArtByMask']), strict=True):
        signal = byid[state_id]
        slot, = effects(signal)
        assert signal['edid'] == 'YSMR_FuryDisplay'+label and U32(field(signal,'SPIT'),20)==0
        assert slot == dict(id=sig_id, mag=0, area=0, duration=0, conditions=[]) and not vmad(byid[sig_id])
        assert fields(byid[sig_id],'SNDD') == ([] if label=='Wind' else [struct.pack('<II',3,0x3edd4)])
        assert U32(field(byid[sig_id],'DATA')) & 0x600 == 0x600
        assert len(models) == 2 and len(members(byid[art_list_id])) == len(models)
        for i, (fx_id, model) in enumerate(zip(members(byid[art_list_id]), models, strict=True)):
            fx = byid[fx_id]
            art = byid[U32(field(fx,'DATA'))]
            assert fx['tag']=='RFCT' and art['tag']=='ARTO'
            path = field(art,'MODL').rstrip(b'\0').decode().replace(chr(92),'/')
            assert path == 'ysmir/fury/'+model+'.nif'
            hand = (b'WEAPON',b'SHIELD')[i]
            raw=(Path(__file__).parent/'package/meshes'/path).read_bytes()
            assert raw.count(b'NamedNode&') == 1 and b'NamedNode&'+hand in raw, model
            nif=Nif(raw)
            assert nif.bytes()==raw and len(nif.indices('BSStripParticleSystem'))==2
            n=len(wind.blocks)
            assert nif.kinds[:n]==wind.kinds and nif.names[:-1]==wind.names and len(nif.blocks)==n+1
            changed={j for j in range(1,n) if wind.blocks[j]!=nif.blocks[j]}
            if label == "Wind":
                assert not changed and raw.count(b'DarkSwirlStripParts.dds')==2
            else:
                assert changed=={76,82,96,102}, (model,changed)
                for j,name in ((76,first.get(label,label)),(96,label)):
                    shader=Shader.read(nif.blocks[j])
                    assert shader.source.replace(chr(92),'/')=='textures/ysmir/fury/'+name+'.dds'
                    assert (folder/(name+'.dds')).is_file()
                    base_shader=Shader.read(wind.blocks[j])
                    shader.source=base_shader.source
                    shader.parameters[9]=base_shader.parameters[9]
                    assert shader.bytes()==wind.blocks[j]
                for j in (82,102):
                    assert nif.blocks[j][:53]+nif.blocks[j][69:]==wind.blocks[j][:53]+wind.blocks[j][69:]
            check(True,model+' preserves Skyrim wind geometry, burst/loop/end keys, particle size, lifetime and speed')
    check(True,'Both camera views share the same seven elemental looks and plain wind')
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
        assert fields(receiver,'SNDD')==fields(named['YSMR_BattleFuryAllySpeed'],'SNDD')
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
            struct.pack_into('<f',expected,4,0)
            struct.pack_into('<I',expected,36,0)
            target = named['YSMR_Elemental_'+('FlameBlast','FrostNova','ThunderClap')[bit]+'EnemyEffect']
            for offset in (24,32,72,92,100):
                expected[offset:offset+4]=field(target,'DATA')[offset:offset+4]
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
        check(True, f'Rank {rank} keeps both speed ENCHs and direct weapon damage; all 64 previous/new mask pairs select identical damage and visual bits, with 1.4.15 target visuals and impact data, native resistance, duration, and secondary AV weights')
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
          f'{variant}: audited all 81 shout ranks, including the hidden enchantment鈥檚 native contact damage and both material-impact wall effects')
    return dict(shouts=sum(map(len, PLAYER_SHOUTS.values())), wordSlots=rank_count, reachableEffects=len(uses),
                pluginEffects=len(owned), distinctEffectsAudited=len(audited), effectsWithSecondaryAV=configured,
                dragonAspect=dict(form=aspect_key, primaryAV=fire_frost[1], secondaryAV=fire_frost[2],
                                  weight=fire_frost[3], ranks=[{'rank': rank, 'magnitude': mag, 'seconds': dur}
                                                              for rank, mag, _, dur in aspect_slots]),
                zeroWeight=findings)


def verify_shout_repairs(original,byid,named,key,limit,summon,decompiled,check):
    def data(i):
        return field(byid[i], 'DATA')

    def src(i):
        return original[key(i)]

    for i in (0x51967,0x51964,0x51969,0x20030D5):
        old=bytearray(field(src(i),'SPIT'))
        struct.pack_into('<I',old,4,U32(old,4)|0x200000)
        assert old==field(byid[i],'SPIT')
    check(True,'All three Call of Valor spells and Summon Durnehviir exclude absorption and reflection')

    wyrm=byid[0x301f990]
    stock=src(wyrm['fid'])
    frost_ids = [0xf810a,0xdd607]
    assert U32(field(stock,'SPCT'))==2 and [U32(b) for b in fields(stock,'SPLO')]==frost_ids
    assert [src(i)['edid'] for i in frost_ids]==['DragonFrostBreathShout04','DragonFrostIceStormShout02']
    assert not fields(wyrm,'SPLO') and not fields(wyrm,'SPCT')
    assert all(i not in byid for i in frost_ids)
    race=src(0x301f98f)
    assert 'Dragonborn.esm:039B8D' in [form(race,U32(b)) for b in fields(race,'SPLO')]
    assert [e['mag'] for e in effects(src(0x3039b8d))]==[100,25,0]
    assert [e['mag'] for e in effects(src(0x3031db9))]==[20]
    baseline=[(t,b) for t,b in stock['fields'] if t not in ('SPCT','SPLO')]
    assert [t for t,b in baseline]==[t for t,b in wyrm['fields']]
    for (t,a),(_,b) in zip(baseline,wyrm['fields'],strict=True):
        if t=='DPLT':
            assert (U32(a),U32(b))==(0x21e81,0xeb249)
        elif t=='AIDT':
            assert a[0]==2 and b==b'\x01'+a[1:] and b[2]==50
        elif t in ('ATKR','RNAM','SNAM','WNAM','ZNAM'):
            assert form(stock,U32(a))==key(U32(b)) and a[4:]==b[4:]
        elif t=='FULL':
            assert b.rstrip(b'\0')==b'Fire Wyrm'
        elif t=='QNAM':
            # Mutagen converts three float tint channels through normalized color values.
            assert all(abs(F32(a,n)-F32(b,n))<=3e-8 for n in (0,4,8))
        else:
            assert a==b,t
    assert U16(field(wyrm,'ACBS'),8)==11 and all(i not in byid for i in (0x301f98f,0x3031db9,0x3039b8d))
    check(True,'Fire Wyrm uses AllowWander and Aggressive without either frost shout. Level 11, energy 50, 20 damage, racial abilities, faction and death script preserved')
    for i in (0x20e16,0x562ea,0x562eb):
        assert U32(data(i))==0x10225805
        assert vmad(byid[i])==[('DLC2VoiceFireBreathScript',[('DLC2BlackBookReward3',1,0x3020e99),('Wyrm',1,0x301f990)])]
    assert not vmad(named['YSMR_FireBreathWallDamage'])
    assert all(U32(data(i),12)==0xffffffff for i in (0x5d16f,0x5d170,0x5d171))
    assert {s.lower()for s,_ in vmad(byid[0x64d68])}=={'magicsetactoralphascript','magicimodscript'}
    check(True,'All breath ranks keep their proper school and death handling. Only the direct Fire Breath activates the wyrm script. Ethereal has no unbound modifier')
    for i in (0x30200bd,0x3028ebb,0x30200bf):
        assert U32(data(i))==0x200205
        assert field(byid[i],'SNDD')==struct.pack('<II',3,named['YSMR_SFX_Cyclone']['fid'])
    for i in (0x30200bd,0x3028ebb,0x30200bf,0x303cecd,0x40008bf,0x40008c0,0x40008c1):
        assert field(byid[i],'KWDA')==struct.pack('<I',0x46b99) and not U32(data(i))&0x100
    loop=fields(byid[0x5a6f6],'CTDA')
    assert [(b[0],U16(b,8),F32(b,4),U32(b,12),U32(b,20)) for b in loop]==[
        (32,263,0,0,0),(1,214,1,0x2c56f,0),(1,214,1,named['YSMR_BattleFuryWeaponBuff']['fid'],0),(0,699,1,0x10e2b4,0)]
    check(True,'Cyclone keeps only its release sound. Battle Fury relays carry MagicShout without dispelling it. The shared wind loop requires drawn weapons and a speed effect')

    slots=effects(summon)
    assert len(slots)==5 and len({e['id']for e in slots})==5
    assert U32(field(summon,'SPIT'),4)&0x200000
    assert (limit['entry'],limit['function'],limit['tabs'],limit['values'])==(68,2,2,[5])
    (tab,c),=limit['conditions']
    assert (tab,c[0],U16(c,8),F32(c,4),U32(c,12),U32(c,20))==(1,0,72,1,summon['fid'],0)
    thresholds=[]
    for rank,e in enumerate(slots):
        assert e['duration']==20 and data(e['id'])==data(slots[0]['id'])
        assert U32(data(e['id']),64)==18 and U32(data(e['id']),8)==named['YSMR_Aspect_dlc2DBAncientDragonborn']['fid']
        if rank==0:
            assert not e['conditions']
        else:
            gate,=e['conditions']
            assert (gate[0],U16(gate,8),U32(gate,12),U32(gate,20))==(96,14,133,0)
            thresholds.append(F32(gate,4))
    assert thresholds==[5,10,15,20]
    check(True,'Conjure Ancients gives one to five distinct 20-second summons in a single dispellable spell. Only that spell receives extra command capacity')

    breath=(decompiled/'DLC2VoiceFireBreathScript.psc').read_text().lower()
    assert all(s in breath for s in ('akcaster == game.getplayer()','dlc2blackbookreward3.getvalue() == 2.0',
        'if !allgood || !spelltarget || !wyrm','allgood = false','game.getplayer().getactorvalue("dragonsouls")',
        'int remaining = 2','int threshold = 5','while threshold <= 30 && (souls >= threshold as float)',
        'remaining += 1','threshold += 5','while remaining > 0','spelltarget.placeactoratme(wyrm, 4, none)','remaining -= 1'))
    assert breath.count('placeactoratme(')==1 and not re.search(r'(mod|set|damage|force)actorvalue\(',breath)
    assert breath.index('event ondying')<breath.index('allgood = false')<breath.index('placeactoratme(')
    lessons=(decompiled/'FreeformHighHrothgarBScript.psc').read_text().lower()
    for word in ('fus','feim','yol'):
        assert f'function give{word}ability()\n  self.learnmeditation(greybeards{word}ability)' in lessons
    assert lessons.count('.addspell(')==1 and '!student.hasspell(lesson' in lessons and 'student.addspell(lesson, true)' in lessons
    assert not any(token in lessons for token in ('removespell','hasmagiceffect','dispelspell'))
    assert not {0xe827d,0xe8281,0xe8282,0xe8283}.intersection(byid)
    for count in range(0,81):
        assert 1+sum(count>=t for t in thresholds)==min(5,1+count//5)
        assert 2+sum(count>=t for t in range(5,31,5))==min(8,2+count//5)
    check(True,'Decompiled Dragon Storm thresholds and native Conjure Ancients conditions match the held-soul tiers. All three original meditation callbacks teach their own ability without removing the others')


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
                expected_spit = bytearray(field(old,'SPIT')[:32])
                if spell == 'Dawnguard.esm:0030D5':
                    struct.pack_into('<I',expected_spit,4,U32(expected_spit,4)|0x200000)
                check(signature(old)==signature(new) and expected_spit==field(new,'SPIT')[:32],
                      f'{shout["edid"]} word {i} retains ordered effects and conditions with verified spell flags')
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
                if k in ('Skyrim.esm:0562EA','Skyrim.esm:0562EB'):
                    a['flags']=hex(int(a['flags'],16)|0x10024800)
                if k=='Skyrim.esm:05D171':
                    a['school']=-1
                if k=='Skyrim.esm:064D68':
                    assert a['scripts'].pop('magicimodbeginloopend') == {}
                if k in ('Dragonborn.esm:0200BD','Dragonborn.esm:028EBB','Dragonborn.esm:0200BF'):
                    a['flags']=hex(int(a['flags'],16)&~0x100)
                for col in ('archetype','actorValue','flags','school','skillUsage','associated','cast','delivery','perk',
                            'scriptAIScore','scriptAIDelay','conditions','explosion'):
                    assert a.get(col)==b.get(col),(k,col)
                if k not in freezes and k!='Dragonborn.esm:03CECD':
                    assert a.get('scripts')==b.get('scripts'),k
    check(True,'Native gameplay fields match with explicit exceptions for breath, Cyclone, Ethereal and summon repairs')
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
          'All 76 voice spells are covered by the 2.5% soul perk, with separate magnitude and duration exceptions')
    for p in growth:
        conditions=[(tab,U16(c,8),U32(c,12),F32(c,4),c[0]&1) for tab,c in p['conditions']]
        exc='YSMR_FixedMagnitudeSpells' if p['entry']==29 else 'YSMR_FixedDurationSpells'
        assert conditions==[(1,560,0x46b99,1,1),(1,372,named['YSMR_ShoutsFormListMagnitude']['fid'],1,0),
                            (1,372,named[exc]['fid'],0,0)]
    verify_miraak_souls(original, output, named, eligible, fixed, durations, check)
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
    fury_samples = verify_fury(game, original, byid, named, ranks, key, power, eligible, fixed, durations, check)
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
    names={0xaa01:'YSMR_SoulTearPiercing',0xfb02:'YSMR_SoulTearCommandLimit',
           0xfb03:'YSMR_SoulTearReanimate',0xfb04:'YSMR_SoulTearReanimateSpell'}
    if not reference_path.is_file():
        # The release build takes all shipped records from the hash-pinned English package.
        from build_release import archive, MAIN
        from audit_release import records
        with archive('1.7.1') as reference_zip:
            pinned=records(reference_zip.read(MAIN))
        soul_ids={0x2007cb3,0x2007cb4,0x2007cb5,0x2016874,0x2015716,0x2015715,0x20038bd}
        soul_ids.update(named[x]['fid'] for x in names.values())
        check(len(soul_ids)==11 and all(all(byid[k][t]==val for t,val in pinned[k].items()) for k in soul_ids),
              'All eleven Soul Tear records match the original verified 1.7.1 FOMOD')
    else:
        assert hashlib.sha256(reference_path.read_bytes()).hexdigest()=='6fec9ea24e93d3eae54a916d9b351bdf0d4fb8092950d2cc6dae3beb1ffd66f5'
        reference=read_groups(reference_path)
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
    check(True,'Soul Tear retains the private reanimation spell and +100 command perk')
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
    assert {n for n in named if n.startswith('YSMR_Storm')} == {'YSMR_StormLightningProjectile',
            'YSMR_StormSurfaceFlash','YSMR_StormSurfaceArc','YSMR_StormSurfaceBeam','YSMR_StormSurfaceBolt'}
    surface=named['YSMR_StormSurfaceBeam']
    visual=named['YSMR_StormSurfaceFlash']
    ambient_spell=named['YSMR_StormSurfaceBolt']
    arc=named['YSMR_StormSurfaceArc']
    assert field(visual,'MODL')==field(original['Skyrim.esm:03BF7A'],'MODL')
    assert field(visual,'OBND')==field(original['Skyrim.esm:03BF7A'],'OBND')
    flash_data=bytearray(field(original['Skyrim.esm:0EAFE3'],'DATA'))
    struct.pack_into('<f',flash_data,32,128.)
    assert field(visual,'DATA')==flash_data
    assert not fields(visual,'EITM') and not fields(visual,'MNAM') and F32(field(visual,'DATA'),24)==F32(field(visual,'DATA'),28)==0
    collision=original['Skyrim.esm:08878B']
    hits={original[form(collision,j)]['edid'] for j, in struct.iter_unpack('<I',field(collision,'CNAM'))}
    assert {'L_GROUND','L_STATIC','L_TERRAIN'}<=hits and not {'L_CHARCONTROLLER','L_BIPED','L_BIPED_NO_CC'}&hits
    proj=bytearray(field(beam,'DATA'))
    struct.pack_into('<I',proj,0,U32(proj,0)|2)
    struct.pack_into('<I',proj,36,visual['fid'])
    struct.pack_into('<I',proj,88,0x8878b)
    assert field(surface,'DATA')==proj and field(surface,'MODL')==field(beam,'MODL')
    struct.pack_into('<II',expected_data,72,surface['fid'],0)
    assert field(arc,'DATA')==expected_data and field(arc,'KWDA')==field(damage,'KWDA')
    assert fields(arc,'SNDD')==fields(damage,'SNDD')
    assert effects(ambient_spell)==[dict(id=arc['fid'],mag=0,area=0,duration=0,conditions=[])]
    check(True,'Surface lightning uses a zero-damage visual, the original impact sound and no force, enchantment or image-space effect')
    wave = original['Skyrim.esm:084B32']
    assert field(wave, 'MODL') == b'Magic\\ShoutAreaExplosion01.nif\x00'
    assert U32(field(wave, 'DATA'), 4) == 0x960ea and F32(field(wave, 'DATA'), 28) == 0
    assert original['Skyrim.esm:09E586']['edid'] == 'MAGShoutPush01Imod'
    assert not {'Skyrim.esm:084B32', 'Skyrim.esm:0960EA', 'Skyrim.esm:09E586'} & output.keys()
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
    soul_rate, = [p['values'][1] for p in growth if p['entry'] == 29]
    storm_samples = []
    for i,voice in enumerate(ranks(0x7097d)):
        stock_voice = original[key(voice['fid'])]
        a, b = signature(voice), signature(stock_voice)
        assert field(voice, 'SPIT') == field(stock_voice, 'SPIT')
        assert key(voice['fid']) in eligible - fixed - durations
        assert a == [(*b[0][:2], 600, *b[0][3:]), *b[1:]] and a[0][3] == 60*(i+1)
        target, stock = winning[a[0][0]], original[b[0][0]]
        assert vmad(target) == vmad(stock) and fields(target,'KWDA') == fields(stock,'KWDA')
        (name, props), = vmad(target)
        stock_props = {k:v for k,t,v in props}
        assert name == 'magicProjectileStormScript'
        assert (stock_props['fRecast'], stock_props['fRecastRand']) == (3, 3)
        # The 1.4.15 release keeps the stock target effects, including hostility and the cast wave.
        assert field(target, 'DATA') == field(stock, 'DATA')
        assert fields(target, 'CTDA') == fields(stock, 'CTDA')
        assert (U32(field(target,'DATA'),76), U32(field(target,'DATA'),132)) == (0x84b32,0x9e586)
        weather, stock_weather=winning[a[1][0]], original[b[1][0]]
        assert vmad(weather)==[(n,[(p,t,ambient_spell['fid'] if p=='SpellRef' else v) for p,t,v in props])
                              for n,props in vmad(stock_weather)]
        ambient, = [dict((n,v) for n,t,v in props) for script,props in vmad(weather) if script.lower()=='magicprojectilestormscript']
        assert ambient['SpellRef']==ambient_spell['fid'] and ambient['PlacedTargetActivator']==0xb79ff
        assert ambient.get('bDontHitCaster',1) and 'magicsetweatherscript' in {n.lower() for n,p in vmad(weather)}
        for tag in ('DATA','KWDA','CTDA'):
            assert fields(weather,tag)==fields(stock_weather,tag)
        bolt = byid[(0xe4cb7, 0xe98a2, 0xe98a3)[i]]
        hit, = effects(bolt)
        d = field(byid[hit['id']], 'DATA')
        assert hit == dict(effects(original[key(bolt['fid'])])[0], id=damage['fid'])
        for souls in (0, 20, 40):
            direct = round(hit['mag'] * (1 + soul_rate * souls), 4)
            storm_samples.append(dict(rank=i+1, souls=souls, directHealth=direct, directMagicka=direct/2))
        assert stock_props['SpellRef'] == bolt['fid'] and key(bolt['fid']) in eligible - fixed
        assert hit['mag']==(40,60,80)[i] and (U32(d,64),U32(d,68),U32(d,88),F32(d,60))==(5,24,25,.5)
        assert (hit['id'],U32(d,72),U32(d,76),U32(d,100))==(damage['fid'],beam['fid'],0xeafe3,0x25dab)
    check(True, 'All three Storm Call releases retain the native shout wave, its sound and the push image modifier')
    check(True, 'Storm Call preserves 1.4.15 targeting, direct strikes and only changes the visual spell reference for the three weather scripts')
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
    verify_valor_glow(game, winning, byid, named, ranks, check)
    check_glow_properties(winning)
    ft_perks={
        0x923f9:'153CD 153CF 5312A 581F5 581F7 581FC 68BCC D799B 10FCF8 10FCF9 10FCFA',
        0x923fa:'581F5 581F8 581F9 79354 105F1F 105F19 79358 58F69 79374 79345 C1E91',
        0x923fb:'79374 58F6F 58F6C 107832 105F33 79349 52D51 52D52 CB407 3AF9E C5C07'}
    memories={0x923f9:0xcda00,0x923fa:0xcd9f7,0x923fb:0xcda01}
    # Class, ordinary spells, spoken shouts. The Sovngarde ability is checked separately.
    summons={
        0x923f9:(0x1317A,'10F7EE 1C789 211F0 10F7ED 10F7EC 45F9C 45F9D 51B16 5AD5E',
                 '13E07 2395A 32920 3F9EA 44250 5D16B 70980'),
        0x923fa:(0x13176,'12FCC','13E07 2395A 32920 44250 5D16B 70980'),
        0x923fb:(0x1CE15,'','13E07 3F9EA 2395A 44250 5D16B 70981')}
    def check_actor(actor, source, summon, root):
        config=bytearray(field(source,'ACBS'))
        called=actor['fid'] in summons
        if called:
            assert U32(config)&0x10 and not U32(config)&0x80
            mask=0x112 if actor['fid']==0x923f9 else 0x102
            struct.pack_into('<H',config,18,U16(config,18)&~mask)
            assert not U16(config,18)&0x10a
        elif root:
            assert not U32(config)&128 and not fields(source,'TPLT')
        else:
            assert U16(config,18)&0x0a==2  # Use Stats, own spell/perk list.
        struct.pack_into('<3H',config,8,100,100,100)
        assert field(actor,'ACBS')==config
        assert [(U32(v),v[4]) for v in fields(actor,'PRKR')]==[(int(p,16),1) for p in ft_perks[summon].split()]
        # The master stores localized string IDs; Mutagen normalizes face float precision.
        ignored={'FULL','SHRT','ACBS','PRKR','PRKZ','QNAM','NAM9'}
        base = actor['fid'] if root else U32(field(source,'TPLT'))
        assert valor_gear(actor) == VALOR_GEAR[base]
        ignored.update({'COCT','CNTO','DOFT'})
        assert U32(field(byid[summon],'TPLT')) == base
        vision = actor['fid'] == memories[summon]
        cls, spells, shouts = summons[summon]
        excluded = {0x10B2DE} if vision else set()
        if actor['fid'] == 0xCD9F7:
            assert vision and spells == '12FCC'
            spells = ''
            excluded.add(0x12FCC)
        assert U32(field(actor,'CNAM')) == cls
        assert fields(actor,'ZNAM') == ([struct.pack('<I',0x44CD0)] if summon==0x923F9 else [])
        assert field(actor,'DNAM')[:36] == field(byid[summon],'DNAM')[:36]
        assert field(actor,'DNAM')[36:] == field(source,'DNAM')[36:]
        powers=[U32(b) for b in fields(actor,'SPLO')]
        expected={int(n,16) for n in (spells+' '+shouts).split()}
        if not vision: expected.add(0x10B2DE)
        assert len(powers)==len(expected)==U32(field(actor,'SPCT')) and set(powers)==expected
        assert powers==[U32(b) for b in fields(byid[summon],'SPLO') if U32(b) not in excluded]
        for n in spells.split():
            assert winning[key(int(n,16))]['tag']=='SPEL'
        for n in shouts.split():
            shout=byid[int(n,16)]
            assert shout['tag']=='SHOU' and [F32(b,8) for b in fields(shout,'SNAM')]==[5.0]*3
        ignored.update({'SPCT','SPLO','CNAM','ZNAM','DNAM'})
        for tag in {t for t,_ in actor['fields']+source['fields']}-ignored:
            assert fields(actor,tag)==fields(source,tag),(actor['edid'],tag)
        for tag in ('QNAM','NAM9'):
            assert len(fields(actor,tag))==len(fields(source,tag))
            for old,new in zip(fields(source,tag),fields(actor,tag)):
                assert len(old)==len(new) and all(abs(F32(old,i)-F32(new,i))<1e-6 for i in range(0,len(old),4))

    for summon in ft_perks:
        base=U32(field(original[key(summon)],'TPLT'))
        for actor_id in (summon,memories[summon],base):
            actor,source=byid[actor_id],original[key(actor_id)]
            check_actor(actor,source,summon,actor_id==base)
            if actor_id!=base: assert U32(field(actor,'TPLT'))==base
        legacy=named['YSMR_Valor_'+byid[base]['edid']]
        assert field(legacy,'ACBS')==field(byid[base],'ACBS') and not fields(legacy,'PRKR')
        check(True,byid[base]['edid']+' shares level 100, 11 perks, class, skills and combat shouts across all three appearances. Only the living hero lacks the glow')
    check([fields(byid[i],'SPLO').count(struct.pack('<I',0x12FCC)) for i in (0xCD9F7,0x44236,0x923FA)] == [0,1,1],
          'Gormlaith knows Healing in Sovngarde and Call of Valor only. MQ206 retains all six combat shouts')
    verify_valor_equipment(byid, memories, 'Main', check)
    check(not any(i in byid for i in (0x36193,0x44241,0x46ef1,0x46ef2,0x503b2)) and
          not any(r['tag'] in ('SCEN','PACK') for r in byid.values()),
          'Ysmir leaves MQ206, MQ304, MQ305, scenes and AI packages untouched')
    scenes = {}
    for master in MASTERS:
        scenes.update(read_groups(game/master, types={'SCEN','PACK'}))
    def story_actions(records):
        return verify_valor_scenes(lambda fid: records[key(fid)])
    check(len(story_actions(winning | scenes)) == 18,
          'Main preserves the quest aliases, Dragonrend, Frost Breath, Gormlaith encounter, ritual and three Clear Skies rounds')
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
        bases={U32(field(byid[h],'TPLT')):h for h in ft_perks}
        check(len(rows)==3 and set(forwarded)==set(bases) and all(r['tag']=='NPC_' for r in rows),
              'The USSEP patch contains exactly the three Skyrim Sovngarde NPC overrides and owns no new forms')
        ussep=Path(os.environ.get('YSMIR_USSEP_PLUGIN',game/'Unofficial Skyrim Special Edition Patch.esp'))
        source_hash=next(i['sha256'] for i in build['inputs'] if i['name'].lower()==ussep.name.lower())
        assert hashlib.sha256(ussep.read_bytes()).hexdigest()==source_hash.lower()
        sources=read_groups(ussep)
        merged = output | read_groups(patch)
        scenes.update(read_groups(ussep, types={'SCEN','PACK'}))
        check(len(story_actions(original | sources | merged | scenes)) == 18,
              'USSEP preserves the same hero aliases and 18 scripted scene actions')
        check_glow_properties(original | sources | merged)
        check(True, 'USSEP retains both visual properties of the Sovngarde glow script')
        secondary_values['USSEP'] = audit_secondary_values('USSEP', original | sources | merged, merged, check)
        for actor_id,summon in bases.items():
            actor,source=forwarded[actor_id],sources[key(actor_id)]
            check_actor(actor,source,summon,True)
            assert all(fields(actor,t)==fields(source,t) for t in ('FULL','SHRT'))
            assert {s.lower() for s,_ in vmad(actor)}=={'defaultblockactivation','uskp_blockpickpocketing'}
        verify_valor_equipment(byid | forwarded, memories, 'USSEP', check)
        check(True,'All three patched heroes retain both USSEP script bindings with the same combat settings and equipment as their summons')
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
    assert len(head)==len(base_head)+2 and [p['entry'] for p in head[:-2]]==[p['entry'] for p in base_head]
    support=byid[head[-2]['ability']]
    listener,=effects(support)
    trigger=byid[listener['id']]
    summon=byid[vmad(trigger)[0][1][0][2]];summon_effect=byid[effects(summon)[0]['id']]
    actor=byid[U32(field(summon_effect,'DATA'),8)]
    assert vmad(trigger)==[('YSMR_AncientDragonborn',[('YSMR_DragonAspectSummon',1,summon['fid'])])]
    assert struct.unpack_from('<3H',field(actor,'ACBS'),8)==(100,100,100) and not U32(field(actor,'ACBS'))&128
    assert [(c[0],F32(c,4),U16(c,8),U32(c,12),U32(c,20)) for c in listener['conditions']]==[
        (0,1.0,214,0x301df9a,0), (0,1.0,72,7,0)]
    stock_props=next(props for name,props in vmad(original['Dragonborn.esm:021731'])
                     if name.lower()=='dlc2dbsummonancientscript')
    stock={name.lower():val for name,kind,val in stock_props if kind==4}
    assert (stock['healthpct'],stock['waittimer'])==(.5,30.0)
    slow_bonus=next(p for p in head[:-2] if any(U32(c,12)==0x48ad0 for _,c in p['conditions']))
    assert slow_bonus['values']==[1.5] and {U32(c,12) for _,c in slow_bonus['conditions']}==(
        {0x48ad0,0x48ad1,0x48ad2}|{named[f'YSMR_SlowTimeWorldSpell{i}']['fid'] for i in (1,2,3)})
    verify_shout_repairs(original,byid,named,key,head[-1],summon,plugin.parent.parent/'verify-decompiled',check)
    for voice in ranks(0x301df92)[1:]:
        names={s.lower() for s,_ in vmad(byid[effects(voice)[0]['id']])}
        assert names=={'magicplayeffectshaderonhitscript','dlc2dragonbornaspectartscript'}
        assert U32(field(byid[effects(voice)[-1]['id']],'DATA'),68)==44
        assert any(e['id']==0x301df98 for e in effects(voice))
    assert [(p['entry'],p['values']) for p in entries(byid[0x301df8f])]==[(35,[1.25]),(29,[1.25])]
    recovery=named['YSMR_DragonAspectRecovery']
    assert key(recovery['fid']) in fixed&eligible and math.isclose(effects(recovery)[0]['mag'],.2,rel_tol=1e-6)
    check(True,'Dragon Aspect keeps elemental defenses, armor, native shouts/perks and fixed 20% cooldown. The player-only hit listener requires the third word and ignores combat state')
    legacy = named['YSMR_BattleFurySoulBuff']
    check(vmad(byid[0x303cecd])[0][0]=='YSMR_BattleFury' and key(legacy['fid']) in eligible and
          quantities(legacy)==quantities(original['Dragonborn.esm:03CECF']),
          'The former Battle Fury delivery and its properties still resolve for existing saves')
    decompiled=plugin.parent.parent/'verify-decompiled'
    def has_soul_rate(script, expression):
        # Champollion can render the same float32 as 0.025 or 0.0250000004.
        match = re.search(re.escape(expression).replace('RATE', r'(\d+\.\d+)'), script)
        return match and struct.pack('<f',float(match[1])) == struct.pack('<f',.025)

    pex=(decompiled/'YSMR_ShoutCooldown.psc').read_text().lower()
    official_timer=(plugin.parent.parent/'inputs/quest-interface/dlc1vqdragonscript.psc').read_text().lower()
    check('registerforsingleupdategametime(fsummontime)' in official_timer and
          'fsummontime = 1.0' in official_timer and
          has_soul_rate(pex, 'durnehviirquest.fsummontime = 1.0 + RATE * self.getactorreference().getactorvalue("dragonsouls")') and
          'akspell == durnehviirshout || akspell == durnehviirspell' in pex and
          'registerforsingleupdategametime' not in pex,
          'Durnehviir scales the official one-game-hour quest timer once per summon without replacing its scene, teaching or departure')
    movement=(decompiled/'YSMR_VoicePush.psc').read_text().lower()
    sync, knockback = movement.split('if !target || !caster', 1)
    check('target != game.getplayer()' in sync and
          'target.setactorvalue("dragonsouls", miraakstolensouls.getvalue())' in sync and
          'return' in sync and 'caster.hasperk(soulpower)' in knockback and
          has_soul_rate(knockback, 'force *= 1.0 + RATE * caster.getactorvalue("dragonsouls")'),
          'The shipped effect syncs the NPC base to the current quest counter and reads the souls held by the caster for knockback')
    ancient = (decompiled/'YSMR_AncientDragonborn.psc').read_text().lower()
    hit=ancient.split('event onhit(',1)[1].split('endevent',1)[0]
    finish=ancient.split('event oneffectfinish(',1)[1].split('endevent',1)[0]
    gate=f'aktarget.getactorvaluepercentage("health") <= {stock["healthpct"]} && !coolingdown'
    delay=f'utility.wait({stock["waittimer"]})'
    cast='ysmr_dragonaspectsummon.cast(aktarget'
    check('bool coolingdown = false' in ancient and 'aktarget == game.getplayer()' in hit
          and hit.index(gate)<hit.index('coolingdown = true')<hit.index(cast)<hit.index(delay)<hit.index('coolingdown = false')
          and ancient.count('.cast(')==1 and ancient.count('.dispelspell(')==1
          and 'aktarget.dispelspell(ysmr_dragonaspectsummon)' in finish
          and all(t not in ancient for t in ('oneffectstart','isincombat','storm','strike','placeatme','remotecast','registerfor','onupdate','xmarker'))
          and [r['fid'] for r in byid.values() for name,_ in vmad(r)
               if name.lower() == 'ysmr_ancientdragonborn'] == [trigger['fid']],
          'Ancient Dragonborn casts only on a hit at or below 50% health, locks for 30 seconds and dispels on effect finish')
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
                selectedShouts=len(changes | effect_changes),furySamples=fury_samples,stormSamples=storm_samples,secondaryActorValues=secondary_values,
                bce=verify_bce(game,winning,check),ussepPatch=ussep_patch), winning
