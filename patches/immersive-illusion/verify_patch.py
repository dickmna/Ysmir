"""Independent binary verification and packaging for the optional patch."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from verify import read_records, field, fields, effects, vmad, U16, U32, F32
from audit_vanilla_flow import read_groups

PATCH_NAME = 'Ysmir - Immersive Illusion Spells Patch.esp'
ZIP_NAME = 'Ysmir-Immersive-Illusion-Spells-Patch-1.2.2.zip'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    records = read_records(path)
    masters = [x.rstrip(b'\0').decode('utf8') for x in fields(records[0], 'MAST')]

    def key(form):
        index = form >> 24
        assert index <= len(masters), ('Invalid master index', path.name, hex(form))
        return (masters + [path.name])[index], form & 0xFFFFFF

    return dict(path=path, records=records, masters=masters, key=key,
                bykey={key(r['fid']): r for r in records[1:]})


def words(mod, record):
    return [(mod['key'](U32(w)), mod['key'](U32(w, 4)), F32(w, 8))
            for w in fields(record, 'SNAM')]


def main():
    parser = argparse.ArgumentParser()
    for name in ('ysmir', 'illusion', 'tweak', 'vanilla', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    ysmir, illusion, tweak = [load(p) for p in (args.ysmir, args.illusion, args.tweak)]
    patch = load(args.output / PATCH_NAME)
    checks = []

    def check(condition, message):
        assert condition, message
        checks.append(message)

    target = ('Skyrim.esm', 0x7097F)
    blind_key = (args.illusion.name, 0xd6b)
    voice_keys=[('Skyrim.esm',0x7430f),(args.illusion.name,0xd6c),(args.illusion.name,0xd6d)]
    impact_key,area_blind_key=(PATCH_NAME,0x800),(PATCH_NAME,0x801)
    missile_key=(PATCH_NAME,0x802)
    check(set(patch['bykey']) == {target,*voice_keys[1:],impact_key,area_blind_key,missile_key},
          'Exactly the Throw Voice shout, its two enhanced spells, two private effects and their invisible projectile')
    check(patch['records'][0]['flags'] & 0x200, 'ESL flag is set')
    check(F32(field(patch['records'][0], 'HEDR')) <= F32(field(ysmir['records'][0], 'HEDR')),
          'Patch does not require a newer plugin header format than Ysmir')
    expected_masters = ['Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'Dragonborn.esm',
                        'GTS Spells Addon.esp', 'Ysmir - Shout System Overhaul.esp',
                        'GTS Spells Throw Voice Tweak.esp']
    check(patch['masters'] == expected_masters, 'Both main mods, the Throw Voice addon, and their official game masters are required')
    result, base, enhanced = [m['bykey'][target] for m in (patch, ysmir, tweak)]
    check(result['tag'] == 'SHOU' and result['flags'] == base['flags'], 'Record type and Ysmir record flags are preserved')
    result_words, base_words, enhanced_words = [words(m, r) for m, r in ((patch, result), (ysmir, base), (tweak, enhanced))]
    check(len(result_words) == 3, 'Exactly three word slots')
    check([w[0] for w in result_words] == [w[0] for w in base_words], 'All original Words of Power retain their identities')
    check([w[1] for w in result_words] == [w[1] for w in enhanced_words] == voice_keys,
          'All word slots retain the original Skyrim and Illusion spell identities')
    check(result_words[0] == base_words[0], 'Rank one remains identical to Ysmir')
    check([w[2] for w in result_words] == [5, 5, 5], 'All ranks have five-second base recovery')
    display = patch['key'](U32(field(result, 'MDOB')))
    check(display == ysmir['key'](U32(field(base, 'MDOB'))) == (args.ysmir.name, 0x812),
          'The patched Throw Voice shout points to the released private Ysmir display static')
    static = ysmir['bykey'][display]
    mesh = 'meshes/' + field(static, 'MODL').rstrip(b'\0').decode().replace('\\','/').lower()
    pinned = json.loads((ROOT / 'inputs/shout-menu-fix-sha256.json').read_bytes())
    check(mesh == 'meshes/ysmir/resources/maginvshoutthrowvoice.nif' and
          F32(field(static, 'DNAM')) == 90 and sha(args.ysmir.parent / mesh) == pinned[mesh],
          'The menu loads the corrected front wave with the original Throw Voice stripe and tiling from the Ysmir main package')
    check(field(result, 'DESC') == field(enhanced, 'DESC'), 'Description includes the existing blindness behavior')
    untouched = lambda r: [(k, v) for k, v in r['fields'] if k not in ('SNAM', 'MDOB', 'DESC')]
    check(untouched(result) == untouched(base), 'Every other SHOU subrecord is byte-identical to Ysmir')
    check(not fields(result, 'VMAD'), 'No script is attached')

    parents = dict(ysmir['bykey'])
    parents.update(illusion['bykey'])
    parents.update(patch['bykey'])
    vanilla=read_groups(args.vanilla)
    lure_key=('Skyrim.esm',0x7430d)
    lure=parents[lure_key]
    stock=vanilla['Skyrim.esm:07430F']
    native=field(vanilla['Skyrim.esm:07430D'],'DATA')
    explosion=vanilla['Skyrim.esm:07430E']
    check(field(lure,'DATA')==native and (U32(native,64),U32(native,84),U32(native,72),U32(native,76))==(43,4,0,0x7430e)
          and field(explosion,'MODL').rstrip(b'\0').lower()==b'magic\\throwvoiceimpact.nif'
          and U32(field(explosion,'DATA'),16)==0x6b51d and vmad(vanilla['Skyrim.esm:06B51D'])[0][0].lower()=='voiceobjectscript',
          'The stock target-location effect resolves to ThrowVoiceImpact.nif and its speaking marker')
    original_blind=illusion['bykey'][blind_key]
    blind_data=field(original_blind,'DATA')
    carrier_key=illusion['key'](U32(blind_data,72))
    carrier=parents[carrier_key]
    check(carrier_key==(args.illusion.name,0xd6a) and field(carrier,'MODL').rstrip(b'\0').lower()==b'effects\\fxemptyobject.nif'
          and U32(field(carrier,'DATA'),36)==0,
          'The Illusion area missile has an empty model and no explosion of its own')
    missile=parents[missile_key]
    projectile_data=bytearray(field(carrier,'DATA'))
    reach=F32(field(vanilla['Skyrim.esm:06F793'],'DATA'),12)
    assert F32(projectile_data,12)==3000 and reach==10000
    struct.pack_into('<f',projectile_data,12,reach)
    check(field(missile,'DATA')==projectile_data and
          [(t,v) for t,v in missile['fields'] if t not in ('DATA','EDID')]==
          [(t,v) for t,v in carrier['fields'] if t not in ('DATA','EDID')],
          'The dedicated invisible projectile retains all GTS properties apart from the native empty missile reach, which covers the full shout range')
    impact,blind=parents[impact_key],parents[area_blind_key]
    check(all(U32(field(effect,'DATA'),88)==0xFFFFFFFF for effect in (lure,impact,blind)),
          'All three Throw Voice ranks use effects with no secondary actor value')
    data=field(impact,'DATA')
    missile_id=missile['fid']
    expected=bytearray(native)
    struct.pack_into('<f',expected,4,1)
    struct.pack_into('<I',expected,72,missile_id)
    check(data==expected and not fields(impact,'CTDA') and F32(blind_data,4)==0,
          'The unconditional native effect owns the only explosion and has selection priority over the zero-cost blind')
    def sounds(mod, effect):
        return [(phase,mod['key'](link)) for v in fields(effect,'SNDD') for phase,link in struct.iter_unpack('<II',v)]
    check(sounds(patch,impact)==sounds(ysmir,lure) and
          patch['key'](U32(field(impact,'MDOB')))==ysmir['key'](U32(field(lure,'MDOB'))),
          'The primary impact retains the Ysmir release audio and inventory model')
    expected=bytearray(blind_data)
    struct.pack_into('<I',expected,72,missile_id)
    for offset in (120,132): struct.pack_into('<I',expected,offset,0)
    check(field(blind,'DATA')==expected and fields(blind,'CTDA')==fields(original_blind,'CTDA') and
          len(fields(blind,'CTDA'))==1 and U16(field(blind,'CTDA'),8)==46 and
          all(fields(blind,t)==fields(original_blind,t) for t in ('KWDA','VMAD','SNDD')),
          'Blindness retains its archetype, actor value, living-target condition and MagicShout; only its secondary visual effects are cleared')
    check(U32(field(blind,'KWDA'))==0x46b99 and U32(blind_data,120)==0xeb86d and U32(blind_data,132)==U32(native,132),
          'The skeleton hit visual and repeated image-space effect are excluded from the radial hit')
    samples = []
    for rank, (_, spell_key, _) in enumerate(result_words, 1):
        owner = patch if rank>1 else ysmir
        spell = parents[spell_key]
        spell_data=field(spell,'SPIT')
        expected=bytearray(field(stock,'SPIT'))
        if rank>1: struct.pack_into('<I',expected,4,1)
        check(spell_data==expected, f'Rank {rank} uses the Skyrim target location, range and zero shout cost')
        spell_effects = effects(spell)
        check(len(spell_effects) == (1 if rank == 1 else 2), f'Rank {rank} retains its original effect count')
        keys=[owner['key'](item['id']) for item in spell_effects]
        check(keys==([lure_key] if rank==1 else [impact_key,area_blind_key]) and
              fields(spell,'EFIT')[0]==field(stock,'EFIT') and not spell_effects[0]['conditions'],
              f'Rank {rank} places one unconditional stock impact, including on an empty wall')
        if rank > 1:
            blind_item = spell_effects[1]
            expected = (40, 250, 15) if rank == 2 else (80, 250, 30)
            check((blind_item['mag'], blind_item['area'], blind_item['duration']) == expected, f'Rank {rank} preserves Illusion base magnitude, area, and duration')
            gts=illusion['bykey'][spell_key]
            check(fields(spell,'EFIT')==fields(gts,'EFIT') and blind_item['conditions']==effects(gts)[1]['conditions']
                  and len(blind_item['conditions'])==1 and U16(blind_item['conditions'][0],8)==323,
                  f'Rank {rank} preserves the exact combat-state rule on blindness alone')
            samples.append(dict(rank=rank, magnitude=blind_item['mag'], area=blind_item['area'], duration=blind_item['duration']))

    # Check dependency validity as well as record resolution. The official
    # game masters precede these orders; these checks do not simulate Skyrim.
    official = {'Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'Dragonborn.esm'}

    def dependencies_satisfied(order):
        loaded = set(official)
        for mod in order:
            if not set(mod['masters']).issubset(loaded):
                return False
            loaded.add(mod['path'].name)
        return True

    check(not dependencies_satisfied((illusion, ysmir, patch, tweak)),
          'The previously reported order with Throw Voice Tweak after the patch violates its explicit dependencies')
    check(not dependencies_satisfied((illusion, ysmir, patch)),
          'The original Throw Voice addon is required, not silently replaced')
    orders = [(ysmir, illusion, tweak, patch), (illusion, ysmir, tweak, patch),
              (illusion, tweak, ysmir, patch)]
    for order in orders:
        check(dependencies_satisfied(order), 'All plugin dependencies load before their dependents in this order')
        winning = {}
        for mod in order:
            winning.update(mod['bykey'])
        check(winning[target] == result, 'Merged SHOU wins: ' + ' -> '.join(m['path'].name for m in order))
        check(winning[display] == static, 'The corrected main-package Throw Voice model wins in this order')
        check(all(w[1] in winning for w in result_words), 'All voice-spell references resolve in this order')

    build = json.loads((args.output / 'build.json').read_text())
    check(build['sha256'] == sha(args.output / PATCH_NAME), 'Builder checksum matches the independently parsed plugin')
    for source in (args.ysmir, args.illusion, args.tweak):
        expected_hash = next(i['sha256'] for i in build['inputs'] if i['file'] == source.name)
        check(sha(source) == expected_hash, f'Source file is unchanged: {source.name}')

    package = args.output / ZIP_NAME
    runtime_readme = (HERE / 'README.txt').read_text(encoding='utf8').split('\nSource/build\n')[0]
    with zipfile.ZipFile(package, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in [(PATCH_NAME, (args.output / PATCH_NAME).read_bytes()),
                           ('README - Ysmir Illusion Patch.txt', runtime_readme.encode('utf8'))]:
            info = zipfile.ZipInfo(name, (2026, 11, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    with zipfile.ZipFile(package) as archive:
        check(archive.testzip() is None, 'Installation archive passes CRC verification')
        check(set(archive.namelist()) == {PATCH_NAME, 'README - Ysmir Illusion Patch.txt'}, 'Archive contains only the patch and installation notes')
        check(hashlib.sha256(archive.read(PATCH_NAME)).hexdigest() == build['sha256'], 'Packaged ESP matches the verified ESP')

    report = dict(status='PASS', patchVersion='1.2.2', ysmirVersion=build['targets']['ysmir'], illusionVersion='1.3.1', menuMesh=mesh,
                  verification='Offline binary and source-reference checks; no in-game execution',
                  records=len(patch['bykey']), newRecords=3, newScripts=0, masters=patch['masters'],
                  preservedBlindness=samples, checks=checks, pluginSHA256=build['sha256'],
                  package=package.name, packageBytes=package.stat().st_size, packageSHA256=sha(package))
    (args.output / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'PASS: {len(checks)} independent checks; package {package.name}, {package.stat().st_size} bytes.')


if __name__ == '__main__':
    main()
