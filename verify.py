"""Read the shipped ESP/PEX/SEQ independently of the Mutagen builder.

Offline structural/behavioral-data validation; this does not run Skyrim.
"""
from pathlib import Path
import struct, zlib, json, hashlib, re, math

ROOT = Path(__file__).resolve().parent
PKG = ROOT / 'package'
REPORT = ROOT / 'reports'
U32 = lambda b, p=0: struct.unpack_from('<I', b, p)[0]
U16 = lambda b, p=0: struct.unpack_from('<H', b, p)[0]
F32 = lambda b, p=0: struct.unpack_from('<f', b, p)[0]

def subrecords(b):
    p, extra = 0, None
    while p < len(b):
        assert p + 6 <= len(b)
        tag, n = b[p:p+4].decode('ascii'), U16(b, p+4)
        p += 6
        if tag == 'XXXX':
            assert n == 4
            extra = U32(b, p); p += 4
            continue
        if extra is not None:
            n, extra = extra, None
        assert p+n <= len(b)
        yield tag, b[p:p+n]
        p += n
    assert p == len(b)

def read_records(path):
    raw = path.read_bytes()
    def walk(start, end):
        p = start
        while p < end:
            assert p+24 <= end
            tag, n = raw[p:p+4].decode('ascii'), U32(raw, p+4)
            if tag == 'GRUP':
                assert n >= 24 and p+n <= end
                yield from walk(p+24, p+n)
                p += n
                continue
            assert p+24+n <= end
            flags, fid = U32(raw, p+8), U32(raw, p+12)
            b = raw[p+24:p+24+n]
            if flags & 0x40000:
                expected = U32(b); b = zlib.decompress(b[4:])
                assert len(b) == expected
            fields = list(subrecords(b))
            edid = next((v.rstrip(b'\0').decode('utf-8') for k,v in fields if k == 'EDID'), '')
            yield dict(tag=tag, fid=fid, version=U16(raw, p+20), flags=flags, fields=fields, edid=edid)
            p += 24+n
        assert p == end
    return list(walk(0,len(raw)))

def verify_soul_healing(script, check):
    s = ' '.join(script.lower().split())
    check(all('event ' + event + '() self.binddragonabsorption()' in s
              for event in ('oninit', 'onplayerloadgame')) and
          'game.getformfromfile(114930, "skyrim.esm") as globalvariable if dragonsabsorbed '
          'lastabsorbed = dragonsabsorbed.getvalueint() self.registerfortrackedstatsevent()' in s,
          'New games and loaded saves snapshot Skyrim DragonsAbsorbed before registering for tracked stats')
    listener = s.split('event ontrackedstatsevent(', 1)[1].split('endevent', 1)[0]
    check('if !soulhealing || arstatname != "dragon souls collected" || !dragonsabsorbed return endif '
          'int count = dragonsabsorbed.getvalueint() if count <= lastabsorbed return endif '
          'lastabsorbed = count actor player = self.getactorreference() '
          'if player as bool && !player.isdead()' in listener and
          re.findall(r'self.restorepool\(player, "([a-z]+)"\)', listener) == ['health','magicka','stamina']
          and s.count('self.restorepool(') == 3,
          'Only a fresh player dragon absorption restores all three pools once, with a living player guard')
    check('float missing = player.getactorvaluemax(pool) - player.getactorvalue(pool) '
          'if missing > 0.0 player.restoreactorvalue(pool, missing) endif' in s
          and not any(op in s for op in ('utility.wait(', '.registerforupdate(', '.registerforsingleupdate(',
                                          '.modactorvalue(', '.forceactorvalue(', '.setactorvalue(')),
          'Restores deficits using effective caps without polling, delays or actor value overrides')


def validate_model_data(records):
    # v39 stores raw texture hashes. v40+ adds a version and two array counts.
    for r in records:
        if r['version'] < 40:
            continue
        for tag, data in r['fields']:
            if tag != 'MODT':
                continue
            assert len(data) >= 12, (r['edid'], 'short MODT')
            version, textures, indices = struct.unpack_from('<3I', data)
            assert version == 2 and len(data) == 12 + 12*textures + 4*indices, (
                r['edid'], 'invalid MODT', r['version'], version, textures, indices, len(data))


def fields(r, tag): return [v for k,v in r['fields'] if k == tag]
def field(r, tag): return fields(r,tag)[0]
def effects(r):
    result = []
    for k,v in r['fields']:
        if k == 'EFID': result.append(dict(id=U32(v),conditions=[]))
        elif k == 'EFIT': result[-1].update(mag=F32(v),area=U32(v,4),duration=U32(v,8))
        elif k == 'CTDA' and result: result[-1]['conditions'].append(v)
    return result

def vmad(r, alias_info=None):
    if not fields(r,'VMAD'): return []
    b = field(r,'VMAD'); p = 0
    version, fmt, count = struct.unpack_from('<HHH',b); p=6
    assert fmt in (1,2) and version in (4,5)
    def string():
        nonlocal p
        n=U16(b,p);p+=2;s=b[p:p+n].decode('utf-8');p+=n;return s
    def value(t):
        nonlocal p
        if t==1:
            fid=U32(b,p+(4 if fmt==2 else 0));p+=8;return fid
        if t==2: return string()
        if t in (3,4):
            v=U32(b,p) if t==3 else F32(b,p);p+=4;return v
        if t==5: v=b[p];p+=1;return v
        if 11<=t<=15:
            n=U32(b,p);p+=4;return [value(t-10) for _ in range(n)]
        raise AssertionError(('Unknown VMAD property',t))
    def scripts(n):
        nonlocal p
        result=[]
        for _ in range(n):
            name=string();status=b[p];p+=1;size=U16(b,p);p+=2;props=[]
            for _ in range(size):
                key=string();t,status=b[p:p+2];p+=2;props.append((key,t,value(t)))
            result.append((name,props))
        return result
    result=scripts(count)
    if r['tag']=='QUST' and p<len(b):
        assert b[p]==2; p+=1
        fragments=U16(b,p);p+=2;string()
        for _ in range(fragments):p+=9;string();string()
        aliases=U16(b,p);p+=2
        for _ in range(aliases):
            # Alias object is serialized before its own version/format header.
            alias_format=U16(b,p+10)
            assert alias_format==fmt==2
            unused,alias,fid=struct.unpack_from('<HhI',b,p);p+=8
            version,fmt,n=struct.unpack_from('<HHH',b,p);p+=6
            assert unused==0 and version==5
            bound=scripts(n);result.extend(bound)
            if alias_info is not None:alias_info.append(dict(quest=fid,alias=alias,scripts=bound))
        assert p==len(b)
    assert p<=len(b)
    return result

def entries(r):
    result, current, tab = [], None, None
    for k, v in r['fields']:
        if k == 'PRKE':
            current = dict(type=v[0],priority=v[2],conditions=[])
            result.append(current)
        elif k == 'PRKF':
            current = None
        elif current is not None:
            if k == 'DATA' and current['type'] == 2:
                current['entry'],current['function'],current['tabs'] = v
            elif k == 'DATA' and current['type'] == 1:
                current['ability'] = U32(v)
            elif k == 'PRKC': tab=v[0]
            elif k == 'CTDA': current['conditions'].append((tab,v))
            elif k == 'EPFD': current['values']=list(struct.unpack('<'+'f'*(len(v)//4),v))
    return result

def verify_shout_audio(shouts, byid, named, winning, check):
    from audit_vanilla_flow import form
    audio = json.loads((REPORT/'shout-audio.json').read_text(encoding='utf-8'))
    pinned = json.loads((ROOT/'inputs/shout-audio-sha256.json').read_text(encoding='utf-8'))
    voices = audio['voices']
    check(voices['path'] == 'Ysmir - Shout System Overhaul.bsa', 'Voice BSA mounts with the Ysmir ESP')
    bsa = (PKG/voices['path']).read_bytes()
    check(hashlib.sha256(bsa).hexdigest() == voices['sha256'] == pinned['voiceBsa'],
          'Voice archive matches the verified original-pitch, echo-only recordings')
    magic, version, start, flags, folders, count, _, name_size, kind = struct.unpack_from('<4s8I', bsa)
    assert (magic, version, flags, kind) == (b'BSA\0', 105, 0x13, 8)
    pos = start + 24 * folders
    paths, blocks = [], []
    for i in range(folders):
        n = U32(bsa, start + 24*i + 8)
        size = bsa[pos]
        folder = bsa[pos+1:pos+size].decode().lower().replace('\\', '/')
        pos += 1 + size
        paths.extend([folder] * n)
        blocks.extend(struct.iter_unpack('<QII', bsa[pos:pos+16*n]))
        pos += 16*n
    names = bsa[pos:pos+name_size].rstrip(b'\0').split(b'\0')
    check(len(blocks) == len(names) == count == 1166, 'All 1,166 native dialogue responses are indexed')
    voice_types, originals, members = set(), set(), set()
    for folder, name, (_, size, offset) in zip(paths, names, blocks):
        prefix, voice, master, actor = folder.split('/')
        assert (prefix, voice) == ('sound', 'voice') and name.endswith(b'.fuz')
        voice_types.add(actor)
        originals.add(master)
        members.add((folder, name))
        assert bsa[offset:offset+8] == b'FUZE\x01\0\0\0' and offset+size <= len(bsa)
        wave = offset + 12 + U32(bsa, offset+8)
        assert wave+12 <= offset+size and bsa[wave:wave+4] == b'RIFF' and bsa[wave+8:wave+12] == b'XWMA'
    check(len(members) == count and len(voice_types) == 10 and originals == {'skyrim.esm','dawnguard.esm','dragonborn.esm'},
          'Every distinct FUZ contains XWMA at its original dialogue path across ten player voice types')
    for name, infos in {
        'Clear Skies': (0x68814,0x68388,0x684DD,0x684FF),
        'Elemental Fury': (0x68813,0x68387,0x684DB,0x684FE),
        'Fire Breath': (0x5D168,0x50344,0x5D169,0x5D16A),
        'Frost Breath': (0x50345,0x5D167,0x50347,0x50346),
    }.items():
        check(all((f'sound/voice/skyrim.esm/{voice}', f'voicepowers_shout{part}_{info:08x}_1.fuz'.encode()) in members
                  for voice in voice_types for part, info in zip(('01a','01b','02','03'), infos)),
              name + ' has all four original dialogue segments for all ten player voice types')

    samples = {x['path']: x for x in audio['samples']}
    prefix = 'sound/fx/ysmir/'
    check(len(samples) == len(audio['samples']) and set(samples) == {prefix+k for k in pinned['samples']},
          'Packaged sample selection matches the source fingerprints')
    for path, sample in samples.items():
        relative = path.removeprefix(prefix)
        assert relative == sample['source'] + '/' + Path(sample['original']).name
        raw = (PKG/path).read_bytes()
        check(raw.startswith(b'RIFF') and raw[8:12] == b'WAVE' and
              hashlib.sha256(raw).hexdigest() == sample['sha256'] == pinned['samples'][relative],
              'Original WAV verified: ' + relative)
    descriptor_files = {
        r['fid']: [v.rstrip(b'\0').decode().lower().replace('\\', '/').removeprefix('data/')
                   for v in fields(r, 'ANAM')] for r in byid.values() if r['tag'] == 'SNDR'
    }
    check(all(descriptor_files.values()) and {p for files in descriptor_files.values() for p in files} == set(samples),
          'Every native sound descriptor resolves and every packaged WAV is referenced')

    def sound(effect, phase=3):
        rows = [pair for slot in fields(effect, 'SNDD') for pair in struct.iter_unpack('<II', slot)]
        assert len(dict(rows)) == len(rows)
        return dict(rows).get(phase)

    approved = json.loads((ROOT/'inputs/shout-release-sounds.json').read_text())
    owners = ['Skyrim.esm','Update.esm','Dawnguard.esm','Dragonborn.esm']
    releases = {}
    for shout in shouts:
        key = f"{owners[shout['fid']>>24]}:{shout['fid']&0xFFFFFF:06X}"
        ranks = []
        for rank, word in enumerate(fields(shout,'SNAM')):
            voice=winning[form(shout,U32(word,4))]
            slots=effects(voice)
            effect=winning[form(voice,slots[0]['id'])]
            descriptor=sound(effect)
            record=byid[descriptor]
            actual=record['edid'] if descriptor>>24==4 else f"{owners[descriptor>>24]}:{descriptor&0xFFFFFF:06X}"
            check(actual==approved[key][rank] and bool(descriptor_files[descriptor]),
                  f"{shout['edid']} rank {rank+1} uses its approved release {actual}")
            ranks.append(record['edid'])
        releases[shout['edid']]=ranks
    for fid, filename in ((0xA28C4, 'mag_shout_elementalfury_on.wav'),
                          (0x5A6F6, 'mag_shout_elementalfury_enchantment_lp.wav')):
        check(descriptor_files[fid] == [prefix+'stormvoice/'+filename],
              'Elemental Fury routes to the verified Storm Voice recording '+filename)
    thunder = {rank: named['YSMR_SFX_UnrelentingForce'+rank] for rank in 'ABC'}
    fury_hit = sound(byid[0x2C56F], 5)
    check(fury_hit == thunder['B']['fid'] and
          descriptor_files[fury_hit] == [prefix+'skyrim/voc_shout_fx_unrelentingforce_b_01.wav'],
          'Elemental Fury uses the dedicated Skyrim Thunder B recording on hit')
    for rank, private in thunder.items():
        private_files = descriptor_files[private['fid']]
        shared_files = descriptor_files[named['VOCShoutFXUnrelentingForceThunder'+rank]['fid']]
        check(all(samples[p]['source'] == 'skyrim' for p in private_files)
              and all(samples[p]['source'] == 'stormvoice' for p in shared_files)
              and [samples[p]['original'] for p in private_files] == [samples[p]['original'] for p in shared_files],
              f'Private thunder {rank} uses the stock takes and the shared descriptor keeps its Storm Voice takes')
    check(releases['UnrelentingForceShout'] == [thunder[rank]['edid'] for rank in 'ABC']
          and releases['ClearSkiesShout'] == [thunder['C']['edid']] * 3,
          'Unrelenting Force uses stock A/B/C and Clear Skies uses stock C at every rank')
    for rank, word in enumerate(fields(byid[0x7097C], 'SNAM'), 1):
        voice = byid[U32(word, 4)]
        slots = [sound(winning[form(voice, e['id'])]) for e in effects(voice)]
        check(slots == [thunder['A']['fid'], None, None],
              f'Marked for Death rank {rank} plays only the stock health-effect thunder')
    for rank, slot in zip('ABC', fields(byid[0x7097d], 'SNAM')):
        voice = byid[U32(slot, 4)]
        for item, expected in zip(effects(voice)[:2], (rank, 'C')):
            descriptor = sound(byid[item['id']])
            check(descriptor == named['YSMR_SFX_UnrelentingForce'+expected]['fid'] and
                  all(samples[p]['source'] == 'skyrim' for p in descriptor_files[descriptor]),
                  f'Storm Call rank {rank} uses original Skyrim {expected} thunder on this release')
    flight = named['YSMR_SFX_BreathFlight']['fid']
    fire_loop = named['YSMR_SFX_FireBreathLoop']['fid']
    for family, effect_ids in [('Fire', (0x20E16, 0x562EA, 0x562EB)), ('Frost', (0x5D16F, 0x5D170, 0x5D171))]:
        for rank, fid in zip('ABC', effect_ids):
            effect = byid[fid]
            projectile = byid[U32(field(effect, 'DATA'),72)]
            check(projectile['edid'] == f'YSMR_{family}Breath{rank}Projectile' and
                  U32(field(projectile,'DATA'),40) == flight and
                  (family != 'Fire' or sound(effect,4) == fire_loop),
                  f'{family} Breath {rank} routes its flight and cast loop independently of shared replacers')
    check(all(samples[p]['source'] == 'skyrim' for d in (flight, fire_loop) for p in descriptor_files[d]),
          'Breath flight and all four fire cast-loop variants are original Skyrim samples')
    for rank, fid in zip('ABC', (0x13E08, 0x7F82E, 0x7F82F)):
        projectile = byid[U32(field(byid[fid],'DATA'),72)]
        flight_id = U32(field(projectile,'DATA'),40)
        check(projectile['edid'] == 'YSMR_UnrelentingForce'+rank+'Projectile' and
              byid[flight_id]['edid'] == 'YSMR_SFX_UnrelentingForceFlight' and
              descriptor_files[flight_id] == [prefix+'skyrim/voc_shout_projectile_push.wav'],
              'Unrelenting Force uses its original projectile sound and native mix: '+rank)
    return dict(voiceFiles=count, playerVoiceTypes=len(voice_types), samples=len(samples),
                sources={s: sum(v['source']==s for v in samples.values()) for s in ('skyrim','airgetlam','stormvoice')},
                releaseSlots=sum(map(len, releases.values())), releases=releases)

def main():
    checks=[]
    def check(ok, message):
        assert ok, message
        checks.append(message)
    path=PKG/'Ysmir - Shout System Overhaul.esp'
    records=read_records(path); header=records[0]; rs=records[1:]
    validate_model_data(rs)
    check(True, "All modern model texture headers have valid lengths")
    byid={r['fid']:r for r in rs}; named={r['edid']:r for r in rs}
    check(len(byid)==len(rs),'All records unique; group/subrecord boundaries valid')
    masters=[v.rstrip(b'\0').decode() for v in fields(header,'MAST')]
    check(masters==['Skyrim.esm','Update.esm','Dawnguard.esm','Dragonborn.esm'],'Only four official masters')
    check(bool(header['flags']&0x200),'ESL flag set')
    own=len(masters)
    check(all(0x800<=(r['fid']&0xFFFFFF)<=0xFFF for r in rs if r['fid']>>24==own),'All new IDs fit legacy ESL range 800-FFF')
    stable=json.loads((ROOT/'inputs'/'stable-formids.json').read_bytes())
    check(all((r['fid']&0xFFFFFF)==stable[r['edid']] for r in rs if r['fid']>>24==own),'Released FormIDs remain stable and are independent of build order')
    check(not any(r['flags']&0x20 for r in rs),'No deleted records')
    check(not any(re.search('phantom|wordwallbroken',r['edid'],re.I) for r in rs),'No Phantom Form records')
    shouts=[r for r in rs if r['tag']=='SHOU']
    from audit_vanilla_flow import form
    from verify_native import audit_native
    native,winning=audit_native(path, byid, named, check)
    quest=named['YSMR_GeneralControllerQuest']
    check(U16(field(quest,'DNAM'))&1 and U32(field(quest,'ALFR'))==0x14,'Native start-enabled player alias installs progression')
    ability = byid[U32(field(quest,'ALSP'))]
    slot, = effects(ability)
    check(not slot['conditions'] and U32(field(ability,'SPIT'),8)==4 and
          U32(field(byid[slot['id']],'DATA'),136)==named['YSMR_DragonSoulPower']['fid'],
          'The forced player alias grants the native ability that installs the soul scaling perk on the caster')
    alias_bindings=[];vmad(quest,alias_bindings)
    check(alias_bindings==[dict(quest=quest['fid'],alias=0,scripts=[('YSMR_ShoutCooldown',[])])],'Cooldown script binds only to the existing player alias, with no properties or new quest')
    check(len(fields(quest,'ALST'))==1 and U32(field(quest,'ALST'))==0,'Player alias ID and count stay unchanged')
    seq=next((PKG/'SEQ').glob('*.seq')).read_bytes()
    check(seq==struct.pack('<I',quest['fid']),'SEQ contains the correct raw quest FormID and no count header')
    script_sources={p.stem.lower():p.read_text(encoding='utf-8-sig') for p in (PKG/'Source'/'Scripts').glob('*.psc')}
    scripts=list((PKG/'Scripts').glob('*.pex'))
    check(not any(r['edid'].startswith('FT_') for r in rs),'All former FT EditorIDs use the YSMR namespace')
    check(not any('FT_' in k for r in rs for n,props in vmad(r) for k,t,v in props),'No FT script property remains in plugin bindings')
    check(not any('FT_' in s for s in script_sources.values()),'No FT identifier remains in shipped script sources')
    ancient=script_sources['ysmr_ancientdragonborn']
    check('Spell Property YSMR_DragonAspectSummon Auto' in ancient and any(n=='YSMR_AncientDragonborn' and any(k=='YSMR_DragonAspectSummon' for k,t,v in props) for r in rs for n,props in vmad(r)),'Renamed Ancient Dragonborn property matches its VMAD binding')
    stock=json.loads((ROOT/'inputs'/'stock-scripts.json').read_text())
    own_scripts={p.stem.lower() for p in scripts};stock_scripts=set(stock)
    check('ysmr_storm' not in own_scripts and 'magicprojectilestormscript' not in own_scripts and 'magicprojectilestormscript' in stock_scripts,'Storm script is supplied by the original game, not bundled or overridden')
    overrides={'dlc2miraakaltaractivator','dlc2voicefirebreathscript','freeformhighhrothgarbscript'}
    check('ysmr_firebreath' not in own_scripts and overrides<=own_scripts and 'dlc2voicefirebreathscript' in stock_scripts,'Fire Breath and the meditation quest keep their original script classes')
    bindings={n.lower() for r in rs for n,_ in vmad(r)}
    word_walls={'wordwalltriggerscript','dlc1wordwalltriggerscript','dlc2wordwalltriggerscript','dbsanctuarywordwalltriggerscript'}
    legacy={'ysmr_frostbreath','ysmr_shrine','ysmr_speedrefresh'}
    active={name for name in bindings if name.startswith('ysmr_')}
    check(not active & legacy and own_scripts==set(script_sources)==active|word_walls|legacy|overrides,
          'Packaged scripts match plugin and alias bindings, seven official script overrides, and three older save dependencies')
    script_hashes={p.relative_to(PKG).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(scripts)}
    check(bindings<=own_scripts|stock_scripts,'Every bound script resolves to package or verified original-game inventory')
    for p in scripts:
        check(p.read_bytes()[:4]==bytes.fromhex('fa57c0de'),'Valid Skyrim PEX header: '+p.name)
    decompiled=ROOT/'verify-decompiled'
    cooldown=next(p for p in decompiled.glob('*.psc') if p.stem.lower()=='ysmr_shoutcooldown').read_text().lower()
    check('extends referencealias' in cooldown and set(re.findall(r'\bevent\s+(\w+)\(',cooldown))=={'oninit','onplayerloadgame','onspellcast','ontrackedstatsevent'},'Player alias handles initialization, existing saves and native casts')
    verify_soul_healing(cooldown, check)
    check(all(k in cooldown for k in ('fiveseconds = self.optionenabled(2554)','soulscaling = self.optionenabled(2555)',
        'soulhealing = self.optionenabled(2556)','if !soulhealing','self.unregisterfortrackedstatsevent()',
        'if fiveseconds && (akspell as shout)','if soulscaling','getformfromfile(localid, "ysmir - shout system overhaul.esp")')),
        'Compiled alias reads installation constants and gates cooldown, healing and Durnehviir')
    replacements=named['YSMR_NPCShoutReplacements']
    check((replacements['fid']&0xffffff)==0x87b and not fields(replacements,'LNAM') and
          'getformfromfile(2171, "ysmir - shout system overhaul.esp")' in cooldown and
          'getformfromfile(2051, "c0da - truth in legends boss shouts.esp")' in cooldown and
          cooldown.count('self.removeshoutpairs(')==2 and
          'removeshout(npcvoice)' in cooldown and 'hasspell(playervoice' in cooldown and
          cooldown.count('self.removenpcshouts()')==2,'Optional NPC cleanup runs on init/load, scoped to the patch-supplied list')
    cooldown=cooldown.split('event onspellcast',1)[1].split('endevent',1)[0]
    check('akspell as shout' in cooldown and 'getactorreference()' in cooldown,'Compiled cooldown listener filters Shout forms and obtains its alias actor')
    check('setvoicerecoverytime(' in cooldown and 'getactorvalue("shoutrecoverymult")' in cooldown and re.search(r'5\.0+\s*\*',cooldown),'Compiled cooldown uses five seconds times the current native recovery multiplier')
    check(not re.search(r'\b(while|register\w*|onupdate\w*|wait\w*|skse|game|getform\w*|setactorvalue|forceactorvalue|modactorvalue)\b',cooldown),'Cooldown contains no polling, waits, SKSE, form lookup or actor-value mutation')
    check('magicshout' not in cooldown and 'getnth' not in cooldown,'Cooldown accepts unknown Shout forms without a keyword, rank filter or SKSE shout API')
    cooldown_samples=[dict(multiplier=m,seconds=5*m) for m in (1,.8,.6,0)]
    for name in sorted(word_walls):
        p=next(p for p in decompiled.glob('*.psc') if p.stem.lower()==name);s=p.read_text().lower()
        check(s.count('game.unlockword(')==1 and s.index('game.unlockword(')>s.index('game.teachword('),'Compiled free word unlock: '+name)
        check('modactorvalue("dragonsouls"' not in s,'Word unlock never debits/refunds souls: '+name)
        check('shoutglobal.setvalue(shoutglobal.getvalue() + 1.0)' in s and 'debug.tracestack(' not in s,
              'Word wall advances the global once with the USSEP setter: '+name)
    ally=(decompiled/'YSMR_BattleFury.psc').read_text().lower().split('if allybuff',1)[1].split('if (akcaster == playerref',1)[0]
    gates=['aktarget == akcaster','aktarget.isdead()', 'aktarget.ishostiletoactor(akcaster)',
           'akcaster.ishostiletoactor(aktarget)', 'aktarget.getequippeditemtype(1)','aktarget.getequippeditemtype(0)',
           'right >= 1 && right <= 6 || left >= 1 && left <= 6']
    cast='allybuff.cast(akcaster as objectreference, aktarget as objectreference)'
    check(ally.count(cast)==1 and all(g in ally.split(cast)[0] for g in gates) and 'enchant' not in ally,
          'Compiled Battle Fury checks both hands and hostility before casting exactly once from the original caster')
    fury=(decompiled/'YSMR_ElementalFury.psc').read_text().lower()
    start=fury.split('event oneffectstart(',1)[1].split('endevent',1)[0]
    hit=start.split('if signal',1)[1].split('bearer =',1)[0]
    check(hit.count('signal.cast(akcaster as objectreference, akcaster as objectreference)')==1
          and hit.count('.cast(')==1 and 'return' in hit and 'random' not in hit and 'aktarget' not in hit,
          'The compiled weapon callback forwards only its native visual result to the wielder; damage and all three random tests reside on the ENCH')
    check('if signal' in start and
          'if signals' in start and 'artbymask.getat(0)' in start and start.index('artbymask.getat(0)')<start.index('"hitframe"')
          and 'return' in start.split('self.updatehands()',1)[1].split('"hitframe"',1)[0]
          and all(x in fury for x in ('event onmagiceffectapply','signals.hasform(akeffect','artbymask.getat(mask)', 'handart.getat(side)',
                  'getequippeditemtype(hand)','rightfx.play(','leftfx.play(',
                  'rightfx.stop(','leftfx.stop(','"weapondraw"','"weaponsheathe"','event onobjectequipped','event onobjectunequipped'))
          and not any(x in fury for x in ('.registerforupdate(','.registerforsingleupdate(', 'firstperson','viewability','utility.wait(')),
          'The carrier alone owns both hand visuals, starts on wind, responds to the native signal and equipment, and cleans up both hands at expiry without camera polling')
    push=(decompiled/'YSMR_VoicePush.psc').read_text().lower()
    check(all(x in push for x in ['caster.pushactoraway(target','getactorvalue("dragonsouls")','0.025','game.getplayer()','force += 5.0']),
          'Compiled Voice Push retains native knockback and player soul scaling')
    assets=json.loads((REPORT/'assets.json').read_text())
    menus=hashlib.sha256()
    for row in sorted(shouts,key=lambda r:r['fid']):
        menus.update(struct.pack('<II',row['fid'],U32(field(row,'MDOB'))))
        for w in fields(row,'SNAM'):
            voice=winning[form(row,U32(w,4))]
            menus.update(struct.pack('<II',voice['fid'],U32(field(voice,'MDOB'))))
    check(menus.hexdigest()=='589c3fb53d5456767fb58cde74174017b9eddabc5be50bd1320a5061ea0423f8',
          'All 27 inventory model links and 81 ranked spell model links match the 1.3.3 installation archive')
    repaired=json.loads((ROOT/'inputs/shout-menu-fix-sha256.json').read_bytes())
    artwork=hashlib.sha256()
    arc='meshes/ysmir/storm/lightning.nif'
    check(hashlib.sha256((PKG/arc).read_bytes()).hexdigest()=='62f83abedc12daf9e2e50a0d49f00aa2bd01d612bcc31145a95fa442d8929d26',
          'The private Storm Call mesh is byte-for-byte the in-game approved Preview 2 main arc')
    for a in sorted(assets,key=lambda asset:asset['path']):
        if a['path'].lower() in repaired or a['path'].lower()==arc or '/ysmir/fury/' in a['path'].lower():continue
        artwork.update(a['path'].encode()+b'\0'+hashlib.sha256((PKG/a['path']).read_bytes()).digest())
    check(artwork.hexdigest()=='1a13eb756b99352bd1e4ad59421585772751d67e24293a32cc07ec0bac4adbd1',
          'The other 19 art files match the paths and bytes in the 1.4.3 installation archive')
    fury_art={row['path'].lower():row['sha256'] for row in assets if '/ysmir/fury/' in row['path'].lower()}
    built_art=json.loads((ROOT/'builder/obj/fury-art/files.json').read_bytes())
    check(fury_art=={n.lower():h for n,h in built_art.items()} and len(fury_art)==23 and
          sum(n.endswith('.nif') for n in fury_art)==16 and sum(n.endswith('.dds') for n in fury_art)==7
          and len(assets)==47 and sum(a['path'].lower().endswith('.nif') for a in assets)==36,
          'Seven elemental pairs and the vanilla gust use sixteen hand models, four V.A.E.R. textures, three paired atlases and the 24 baseline assets')
    menu_paths={0x10ea48:'inventory/maginvshoutselfwhite',0x10ea47:'inventory/maginvshoutpinkmagic',
                0x10f0fc:'inventory/maginvshoutfrost',named['YSMR_MAGINVShoutThrowVoice']['fid']:'resources/maginvshoutthrowvoice'}
    for static_id,expected in menu_paths.items():
        display=byid[static_id]
        mesh='meshes/'+field(display,'MODL').rstrip(b'\0').decode().replace('\\','/').lower()
        check(mesh=='meshes/ysmir/'+expected+'.nif' and display['tag']=='STAT' and F32(field(display,'DNAM'))==90 and
              repaired[mesh]==hashlib.sha256((PKG/mesh).read_bytes()).hexdigest(),
              'Corrected front-wave mesh resolves at the original 90 degree angle: '+mesh)
    check(set(repaired)<={a['path'].lower() for a in assets},'Both shared and private repaired meshes are shipped')
    for a in assets:
        check(hashlib.sha256((PKG/a['path']).read_bytes()).hexdigest()==a['sha256'],'Verified standalone asset: '+a['path'])
        check('/ysmir/' in a['path'].lower() and b'forceful tongue' not in (PKG/a['path']).read_bytes().lower(),'Asset and embedded texture paths use only the Ysmir namespace: '+a['path'])
    for r in rs:
        for model in fields(r,'MODL'):
            model_path=model.rstrip(b'\0').decode('utf-8').replace('\\','/')
            check('forceful tongue' not in model_path.lower(),'No old model namespace: '+r['edid'])
            if model_path.lower().startswith('ysmir/'):
                check((PKG/'meshes'/model_path).is_file(),'Custom Ysmir model reference resolves locally: '+r['edid'])
    asset_paths={a['path'].lower() for a in assets}
    check(arc in asset_paths and all(p not in asset_paths and not (PKG/p).exists() for p in (
        'meshes/magic/lightningbolt03.nif','meshes/mps/mpsshockimpacts02.nif','meshes/ysmir/storm/strikeimpact.nif')),
          'Only the shout-specific main beam is supplied, leaving shared beams and hit sparks to the game')
    fire_shout=byid[0x3F9EA]
    fire_display=0x10EA46  # Skyrim.esm MAGINVShoutFire
    check(U32(field(fire_shout,'MDOB'))==fire_display and fire_display not in byid,
          'Fire Breath inherits the original Skyrim shout inventory static')
    for slot in fields(fire_shout,'SNAM'):
        spell=byid[U32(slot,4)]
        primary=byid[effects(spell)[0]['id']]
        check(all(U32(field(r,'MDOB'))==fire_display for r in (spell,primary)),
              'Fire Breath rank resolves to the same Skyrim inventory model: '+spell['edid'])
    for mesh in ('meshes/ysmir/inventory/fire.nif','meshes/magic/maginvshoutfire.nif'):
        check(mesh not in asset_paths and not (PKG/mesh).exists(),'FT Fire Breath mesh excluded: '+mesh)
    check('meshes/ysmir/inventory/bendwill.nif' in asset_paths,'Bend Will inventory model uses its private Ysmir path')
    check('meshes/dlc02/effects/maginvshoutbendwill.nif' not in asset_paths,'Bend Will keeps the shared Dragonborn inventory mesh clear of loose overrides')
    check(not any('phantom' in a['path'].lower() or 'powerwordsah' in a['path'].lower() for a in assets),'Removed Phantom Form models and word-wall mesh stay excluded')
    shout_audio = verify_shout_audio(shouts, byid, named, winning, check)
    build=json.loads((REPORT/'build.json').read_text())
    retired={'YSMR_Valor_'+n for n in ('FelldirTheOld','GormlaithGoldenHilt','HakonOneEye')}
    retired.update('YSMR_Absorb_DLC1DragonDrainVitality'+n+'Effect' for n in ('Health','Magicka','Stamina'))
    retired.update(('YSMR_BattleFuryAllySpeed','YSMR_BattleFuryAllySpeedNormalized'))
    retired.update('YSMR_Elemental_VoiceElementalFury'+str(rank)+suffix for rank in (1,2,3) for suffix in ('','Normalized'))
    check(set(build['unreferencedPrivateRecords'])==retired and all(name in named for name in retired),
          'All private forms have references except the released hero, private absorb and direct-speed records kept for old saves')
    check(not build['unresolved'] and build['sha256'].lower()==hashlib.sha256(path.read_bytes()).hexdigest(),'Builder link validation and checksum match this binary')
    result=dict(status='PASS',verification='Offline only; no in-game execution',records=len(rs),
                newRecords=sum(r['fid']>>24==own for r in rs),shouts=len(shouts),shoutSlots=sum(len(fields(r,'SNAM')) for r in shouts),
                scripts=len(scripts),scriptSHA256=script_hashes,
                scriptUsage=dict(bound=sorted(active),wordWallOverrides=sorted(word_walls),gameplayOverrides=sorted(overrides),legacySaveDependencies=sorted(legacy)),
                assets=len(assets),native=native,checks=checks,playerCooldownSamples=cooldown_samples,
                pluginSHA256=hashlib.sha256(path.read_bytes()).hexdigest())
    result['shoutAudio'] = shout_audio
    (REPORT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('checks','slowTimeSamples','shoutAudio')},indent=2))
    print(f"Verified {shout_audio['releaseSlots']} release slots, {shout_audio['samples']} WAVs and {shout_audio['voiceFiles']} voices")
    print('Passed',len(checks),'offline assertions')

if __name__=='__main__': main()
