"""Independent ZIP, plugin, FormID, installer, mesh and compiled-logic checks for 2.0."""
from package_runtime import *
from audit_release import records
from verify import fields, field, vmad, effects, entries, U32, F32, validate_model_data
from audit_vanilla_flow import read_groups, form, MASTERS
from test_runtime import exchange_tests,alias_tests
import math, struct
from xml.etree import ElementTree as ET
sys.path.insert(0,str(ROOT/'patches/bce-shout-models'))
from models import Nif, Shader, unpack
GAME=Path(os.environ['YSMIR_GAME_DATA'])

def check_art(z):
    raw=z.read('Exchange/'+ART[0])
    nif=Nif(raw)
    assert nif.bytes()==raw and len(nif.blocks)==188
    assert unpack('6I',nif.blocks[0],76)==(5,2,9,164,169,179)
    assert nif.indices('bhkSphereShape')==[165] and nif.indices('bhkCollisionObject')==[167]
    assert unpack('IHI',nif.blocks[167])==(164,129,166)
    assert unpack('I',nif.blocks[166])==(165,) and unpack('3f',nif.blocks[166],52)==(0,0,0)
    assert all(max(map(abs,unpack('3f',nif.blocks[i],16)))<.001 for i in [2,9,164,169,179])
    assert unpack('I',nif.blocks[164],68)==(167,) and unpack('2I',nif.blocks[164],72)==(1,168)
    assert unpack('2I',nif.blocks[169],72)==(1,170) and U32(nif.blocks[170],92)==171
    assert unpack('2I',nif.blocks[179],92)==(180,187)
    assert unpack('HHI',nif.blocks[6],108)==(2,4,140)
    # Read the stock material independently from the game archive. A tinted
    # DDS or boosted panel alpha changes the hue even if tint values match.
    from archive import Archive
    src=Archive(GAME/'Skyrim - Meshes0.bsa')
    base=Nif(src.read('meshes/dlc02/dungeons/apocrypha/respec/aporespecillusion.nif'))
    # Follow the link from the root to the native rotation controller and
    # compare all six billboard subtrees, including their keyed flicker.
    stars=[i for i in nif.indices('NiBillboardNode') if nif.name(i).startswith('BillboardStar')]
    assert stars==[14,39,64,89,114,139]
    assert unpack('2I',nif.blocks[9],72)==(1,13) and U32(nif.blocks[9],8)==10
    assert unpack('7I',nif.blocks[13],72)==(6,*stars)
    assert nif.names[1:]==base.names[1:] and nif.kinds==base.kinds and nif.types==base.types
    assert len(nif.indices('BSTriShape'))==23
    # No star, controller or link edits. The only modified blocks are
    # the emblem, its material, and the translations that centre the asset.
    assert {i for i,block in enumerate(nif.blocks) if block!=base.blocks[i]}=={2,6,7,9,164,166,169,179}
    for i,offset in [(2,16),(9,16),(164,16),(166,52),(169,16),(179,16)]:
        assert nif.blocks[i][:offset]==base.blocks[i][:offset]
        assert nif.blocks[i][offset+12:]==base.blocks[i][offset+12:]
    for i in stars:
        assert U32(nif.blocks[i],72)==3
        shapes=unpack('3I',nif.blocks[i],76)
        layers=[Shader.read(nif.blocks[U32(nif.blocks[j],92)]).source.lower().split(chr(92))[-1] for j in shapes]
        assert sorted(layers)==['','fxbrightfash01.dds','intperkstars01.dds']
    assert len(set(unpack('3f',nif.blocks[i],16) for i in stars))==6
    ref=Shader.read(base.blocks[7])
    actual=Shader.read(nif.blocks[7])
    assert actual.parameters==ref.parameters and actual.prefix==ref.prefix and actual.gradient==ref.gradient
    assert nif.blocks[8]==base.blocks[8]
    ref_alpha=max(base.blocks[6][147:116+45*32:32])
    assert ref_alpha==165 and all(nif.blocks[6][144+32*i:148+32*i]==bytes([255,255,255,ref_alpha]) for i in range(4))
    assert Shader.read(nif.blocks[7]).source.replace('\\','/')==ART[1]
    dds=z.read('Exchange/'+ART[1])
    assert dds[:4]==b'DDS ' and unpack('II',dds,12)==(1024,1024) and U32(dds,28)==11
    assert len(dds)==128+sum(4*(1024>>i)**2 for i in range(11))
    for c in range(3):
        channel=dds[128+c::4]
        assert channel==bytes([255])*len(channel), 'All mip levels must use neutral white RGB'
    alpha=dds[131:128+4*1024**2:4]
    # Trace the high-contrast ink on the packed DDS, excluding the soft glow.
    # Three unbroken, isolated paths: left dragon, down arrow, right dragon.
    ink={i for i,v in enumerate(alpha) if v>=120}
    paths=[]
    while ink:
        stack=[ink.pop()]
        points=[]
        while stack:
            pos=stack.pop()
            points.append(pos)
            for off in (-1025,-1024,-1023,-1,1,1023,1024,1025):
                if pos+off in ink:
                    ink.remove(pos+off)
                    stack.append(pos+off)
        x=[i%1024 for i in points]
        y=[i//1024 for i in points]
        paths.append([min(x),min(y),max(x),max(y)])
    paths.sort()
    assert len(paths)==3 and max(alpha)==255,paths
    left,arrow,right=paths
    assert left[2]<510 and right[0]>514 and left[1]<100 and right[1]<100
    assert left[3]>920 and right[3]>920 and arrow[0]<460 and arrow[2]>564
    assert 606<arrow[1]<624 and 870<arrow[3]<887
    # The long shaft, both barbs and the downward tip must survive mip generation.
    for j in range(634,718):
        row=alpha[j*1024:(j+1)*1024]
        assert max(row[496:508])>200 and max(row[516:528])>200 and row[512]<90
    assert all(max(alpha[j*1024+416:j*1024+608])==0 for j in range(490,564))
    assert max(alpha[730*1024+446:730*1024+462])>180
    assert max(alpha[730*1024+562:730*1024+578])>180
    for level in range(1,5):
        size=1024>>level
        start=128+sum(4*(1024>>i)**2 for i in range(level))
        mip=dds[start+3:start+size*size*4:4]
        for y in range(642>>level,710>>level):
            assert max(mip[y*size+(488>>level):y*size+(536>>level)])>32
    return dict(mesh=sha(raw),texture=sha(dds),nodes=len(nif.blocks),collisionRadius=round(F32(nif.blocks[165],4)*69.991,2),
                starCount=len(stars),stars=[nif.name(i) for i in stars],nativeStarAnimation=True,
                closedProfiles=paths,shaftMipsTested=5,stockMaterial=True,whiteMaskMips=11,
                tintRGB=[round(c*255) for c in actual.parameters[5:8]],vertexAlpha=ref_alpha,
                effectMultiplier=actual.parameters[9])

def summit(r):
    tree=r[0x40009fd]; ref=r[0x40009fe]
    assert tree['tag']=='ACTI' and ref['tag']=='REFR' and ref['flags']==0x400
    assert field(tree,'MODL').decode().rstrip('\0').replace('\\','/')==ART[0][7:]
    assert U32(field(tree,'SNAM'))==0x301e2ae
    assert U32(field(ref,'NAME'))==tree['fid'] and unpack('II',field(ref,'XESP'))==(0x3039d98,0)
    [(script,props)]=vmad(tree)
    assert script=='DLC2MiraakAltarActivator'
    assert {k[5:]:v for k,t,v in props}==dict(Pages=0x40009f2,Summit=0x30179d7,Reward=0x3029a26,
                                               Combat=0x301ff36,NoSouls=0x301fe96)
    assert not fields(r[0x301c0b2],'OFST') and not fields(r[0x301c0b2],'RNAM')
    spot=unpack('3f',field(ref,'DATA'))
    assert abs(math.dist(spot[:2],(2507.347,17117.195))-400)<.01
    base=(GAME/'Dragonborn.esm').read_bytes()
    def positions(raw,idx):
        found={}
        for hit in re.finditer(rb'REFR....[\x00-\xff]{4}....',raw,re.S):
            start=hit.start()
            fid=U32(raw,start+12)
            if fid>>24 not in idx or U32(raw,start+8)!=0xc00:continue
            local=fid&0xffffff
            if (fid>>24==idx[0] and 0x39d87<=local<=0x39d98) or (len(idx)>1 and fid>>24==idx[1] and 0x143<=local<=0x145):
                from verify import subrecords
                data=dict(subrecords(raw[start+24:start+24+U32(raw,start+4)]))
                x,y,z,_,_,angle=unpack('6f',data['DATA'])
                found[local]=(x+712*math.sin(angle),y+712*math.cos(angle),z+65.785)
        return found
    outer=positions(base,[2])
    assert len(outer)==18
    def clearance(rows):
        near=min(math.dist(spot,v) for v in rows.values())
        assert near>300
        return round(near,2)
    result=dict(position=spot,radius=400,outerRadius=712,stockNearest=clearance(outer))
    cn=GAME/'ConstellationsNewSkills.esp'
    if cn.is_file():
        other=records(cn.read_bytes())
        match=other[0x401c0b2]
        world=[(k,v[:3]+b'\x03' if len(v)==4 and v[3]==4 else v) for k,v in match['fields']]
        assert world==r[0x301c0b2]['fields']
        outer.update(positions(cn.read_bytes(),[4,5]))
        assert len(outer)==21
        result.update(constellationsNearest=clearance(outer),constellationsCount=len(outer),worldFieldsMatch=True)
    return result

# Each variant is compared against the signed-off 1.7.1 records by field.
# These twelve NPCs retain their flags, template links and unrelated powers.
HEROES={0x44236,0x44237,0x44238,0x923F9,0x923FA,0x923FB,0xCDA00,0xCD9F7,0xCDA01,
        0x4000897,0x4000898,0x4000899}
FELLDIR={0x44237,0x923F9,0xCDA00}
MASTER_SPELLS={0x7E8E5,0x7E8E4,0x7A82B,0xCDB70}

def check_heroes(rows,original,patch=False):
    ids={0x44236,0x44237,0x44238} if patch else HEROES
    if patch:
        assert rows.keys()==original.keys()==ids|{0}
        assert rows[0]==original[0]
    else:
        ancient=rows[0x400088E]
        cfg=field(ancient,'ACBS')
        assert ancient==original[0x400088E] and not U32(cfg)&0x80
        assert struct.unpack_from('<3H',cfg,8)==(100,100,100)
    for k in ids:
        old=original[k]
        powers=[U32(b) for b in fields(old,'SPLO')]
        remove=MASTER_SPELLS if k in FELLDIR else set()
        assert (set(powers)&MASTER_SPELLS)==remove
        expected=[]
        for tag,data in old['fields']:
            if tag=='ACBS':
                assert not U32(data)&0x80
                data=data[:8]+struct.pack('<3H',100,100,100)+data[14:]
            elif tag=='SPCT':
                assert U32(data)==len(powers)
                data=struct.pack('<I',len(powers)-len(remove))
            elif tag=='SPLO' and U32(data) in remove:
                continue
            expected.append((tag,data))
        assert rows[k]==dict(old,fields=expected),old['edid']
    return sorted(rows[k]['edid'] for k in ids)

def verify():
    stable=json.loads((ROOT/'inputs/stable-formids.json').read_bytes())
    with archive('1.7.1') as z:
        old=records(z.read(MAIN))
        old_patch=records(z.read(USSEP))
    with archive('1.8.0') as z: donor=records(z.read(MAIN))
    stock={}
    for m in MASTERS:stock.update(read_groups(GAME/m,{'SHOU','SPEL','PERK','MGEF'}))
    # Resolve spell ranks independently from the official records.
    sk=lambda fid:stock[f'Skyrim.esm:{fid:06X}']
    spells={U32(v) for v in fields(old[0x923F9],'SPLO') if U32(v)!=0x10B2DE and sk(U32(v))['tag']=='SPEL'}
    assert len(spells)==13
    perks={i:sk(U32(field(sk(i),'SPIT'),32))['edid'] for i in spells}
    assert {i for i,p in perks.items() if 'Master100' in p}==MASTER_SPELLS
    assert {i for i in spells if any(U32(field(sk(U32(v)),'DATA'),40)>=100 for v in fields(sk(i),'EFID'))}==MASTER_SPELLS
    assert sum(sk(U32(v))['tag']=='SHOU' for v in fields(old[0x923F9],'SPLO'))==7
    masters=['Skyrim.esm','Update.esm','Dawnguard.esm','Dragonborn.esm']
    report=dict(version='2.0.0',sha256=sha(OUT.read_bytes()),inputs=INPUTS,variants={},gameTested=False)
    stage=OBJ/'trace-input'
    with ZipFile(OUT) as z:
        assert not z.testzip() and len(set(n.lower() for n in z.namelist()))==len(z.namelist())
        assert not any(n.lower().endswith(('.dll','.bat','.psc','.exe')) for n in z.namelist())
        assert ET.fromstring(z.read('fomod/info.xml')).findtext('Version')=='2.0.0'
        cfg=ET.fromstring(z.read('fomod/ModuleConfig.xml'))
        group=cfg.find('.//group')
        assert group.attrib['type']=='SelectAny' and len(group.findall('plugins/plugin'))==5
        assert z.read('fomod/dragonborn.png')==(ROOT/'reports/dragonborn-preview.png').read_bytes()
        report['art']=check_art(z)
        assert z.read(USSEP)==(PKG/'USSEP'/Path(USSEP).name).read_bytes()
        report['heroes']=dict(level=100,ancientDragonbornLevel=100,
            removedMasterSpells=sorted(sk(i)['edid'] for i in MASTER_SPELLS),
            remainingSpells=sorted(sk(i)['edid'] for i in spells-MASTER_SPELLS),shouts=7,
            ussepOverrides=check_heroes(records(z.read(USSEP)),old_patch,True))
        assert len([n for n in z.namelist() if n.startswith('Walls/')])==4
        for n in SCALED:
            assert z.read('Fixed/Scripts/'+n+'.pex')==(OBJ/'fixed'/(n+'.pex')).read_bytes()
            assert b'dragonsouls' not in z.read('Fixed/Scripts/'+n+'.pex').lower()
        for i in range(16):
            raw=z.read(f'Variants/{i:X}/'+MAIN_NAME)
            r=records(raw)
            validate_model_data(r.values())
            assert r[0]['flags']&512 and [v.decode().rstrip('\0') for v in fields(r[0],'MAST')]==masters
            assert all(stable[x['edid']]==k&0xffffff for k,x in r.items() if k>>24==4)
            assert all(not x['flags']&32 for x in r.values())
            assert U32(field(r[0],'HEDR'),8)==(0x9ff if i&8 else 0x9fd)
            assert [F32(field(r[0x40009fa+j],'FLTV')) for j in range(3)]==[(i>>j)&1 for j in range(3)]
            assert all(r[0x40009fa+j]['flags']==64 for j in range(3))
            removed=set() if i&2 else {0x3017f7d,0x301fb98}
            assert old.keys()-r.keys()==removed
            added={0x40009fa,0x40009fb,0x40009fc}
            if i&8:
                added.update([0x301c0b2,0x301c263,0x40009fd,0x40009fe,*range(0x40009f2,0x40009fa)])
                for fid in range(0x40009f2,0x40009fa):assert r[fid]==donor[fid]
            assert r.keys()-old.keys()==added
            heroes=check_heroes(r,old)
            allowed={0,0x4000824,0x4000890}|HEROES
            for k,x in r.items():
                if x['tag']!='SHOU':continue
                allowed.add(k)
                key=f'{masters[k>>24]}:{k&0xffffff:06X}'
                base=fields(stock[key],'SNAM')
                assert len(base)==len(fields(x,'SNAM'))==3
                for rank,s in enumerate(fields(x,'SNAM')):
                    assert s[:8]==fields(old[k],'SNAM')[rank][:8]
                    assert F32(s,8)==(5 if i&1 else F32(base[rank],8))
                assert x['flags']==(128 if not i&1 and k==0x301df92 else 0)
            assert all(r[k]==old[k] for k in old.keys()-allowed-removed)
            assert sum(x['tag']=='SHOU' for x in r.values())==27
            perk=r[0x4000824]
            assert len(entries(perk))==(5 if i&2 else 0)
            assert (b'2.5%' in field(perk,'DESC'))==bool(i&2)
            assert (b'restores' in field(perk,'DESC'))==bool(i&4)
            assert effects(r[0x4000890])==effects(old[0x4000890])[:5 if i&2 else 1]
            if i==15:
                assert {k for k in old if k and r[k]!=old[k]}==HEROES
                report['heroes']['updatedRecords']=heroes
                report['preserved171']=len(old)-1-len(HEROES)
                report['summit']=summit(r)
            report['variants'][f'{i:X}']=dict(sha256=sha(raw),records=len(r)-1)
        patch='Ysmir - Immersive Illusion Spells Patch.esp'
        on=records(z.read('Optional/'+patch))
        off=records(z.read('Optional/Official/'+patch))
        assert {k for k in on if on[k]!=off[k]}=={0x7097f}
        for data,cd in [(on,[5,5,5]),(off,[30,15,5])]:
            assert [F32(v,8) for v in fields(data[0x7097f],'SNAM')]==cd
        assert all(x[:8]==y[:8] for x,y in zip(fields(on[0x7097f],'SNAM'),fields(off[0x7097f],'SNAM')))
        z.extractall(DIST/'unpack')
        for n in ['Exchange/'+EXCHANGE,'Core/Scripts/'+SCRIPT+'.pex']:
            save(stage/Path(n).name,z.read(n))
        report['exchangeScenarios']=exchange_tests(stage/Path(EXCHANGE).name)
        report['aliasScenarios']=alias_tests(stage/(SCRIPT+'.pex'),False)
    if '--bce' in sys.argv:
        with ZipFile(ADDON) as z:
            p=stage/'academy'/(SCRIPT+'.pex')
            save(p,z.read('Scripts/'+p.name))
            report.update(academyScenarios=alias_tests(p,True),academySHA256=sha(ADDON.read_bytes()))
    report['status']='PASS'
    save(ROOT/'reports/readback-2.0.0.json',json.dumps(report,indent=2).encode())
    print('Verified',len(report['variants']),'plugins and',len(report['exchangeScenarios']),'exchange scenarios', report['summit'])
if __name__=='__main__':verify()
