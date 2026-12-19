"""Build from the signed-off 1.7.1 payload. Import only the exchange pages from 1.8.0."""
from pathlib import Path
import os, json, hashlib, subprocess, re, sys, shutil
from zipfile import ZipFile
from audit_release import clean_header, sha, MAIN, USSEP
ROOT=Path(__file__).parent.resolve()
PKG=ROOT/'package'
OBJ=ROOT/'builder/obj'
SCRIPT='YSMR_ShoutCooldown'
BCE='C0DA and Canon - overwrite patches - Ysmir 2.0.0 BCE'
MAIN_NAME=Path(MAIN).name
WALLS={'dbsanctuarywordwalltriggerscript','dlc1wordwalltriggerscript','dlc2wordwalltriggerscript','wordwalltriggerscript'}
SCALED={'YSMR_VoicePush','DLC2VoiceFireBreathScript','YSMR_BattleFury'}
INPUTS={'1.7.1':'35dccd1614ee0b59239e8654b0818fef60bf4048bb7be87638f9e04e70a473fe',
        '1.8.0':'35b310a676ae6431a4678e8cf73ae36a6998dc172408b2a1eb6624e3ae75f11f'}
def archive(v):
    path=Path(os.environ['YSMIR_RELEASE_DIR'])/f'Ysmir - Shout System Overhaul v{v} - FOMOD.zip'
    assert sha(path.read_bytes())==INPUTS[v], path
    return ZipFile(path)

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data)

def decompile(pex,dst):
    dst.mkdir(parents=True,exist_ok=True)
    subprocess.run([os.environ['YSMIR_CHAMP'],pex,'-p',dst,'--no-debug-line'],check=True,stdout=subprocess.PIPE)

def compile_script(src,folder):
    folder.mkdir(parents=True,exist_ok=True)
    imports=';'.join(str(p) for p in (src.parent,ROOT/'inputs/quest-interface',os.environ['YSMIR_PAPYRUS']))
    subprocess.run([os.environ['YSMIR_COMPILER'],src.stem,'-i='+imports,'-o='+str(folder),'-f='+os.environ['YSMIR_FLAGS']],cwd=src.parent,check=True)
    pex=folder/(src.stem+'.pex')
    save(pex,clean_header(pex.read_bytes(),src.name))
    return pex

def unscaled(name,src):
    # Keep the original variable layout and all base mechanics, including the +5 push.
    if name=='YSMR_VoicePush':
        src=src[:src.index('  If MiraakStolenSouls')]+'  If MiraakStolenSouls\n    Return\n  EndIf\n'+src[src.index('  If !Target || !Caster'):]
        src=src[:src.index('  If isPlayer ||')]+src[src.index('  Caster.PushActorAway'):]
    if name=='DLC2VoiceFireBreathScript':
        src=src[:src.index('    ; Dragon Storm')]+'    Int remaining = 2\n'+src[src.index('    While remaining > 0'):]
    if name=='YSMR_BattleFury':
        src=src[:src.index('  If akCaster == PlayerRef')]+'  If DLC2VoiceElementalFury\n'+src[src.index('    DLC2VoiceElementalFury.Cast'):]
    assert 'GetActorValue("DragonSouls")' not in src
    return src

def prepare():
    sys.path.insert(0,str(ROOT/'patches/bce-shout-models'))
    from archive import Archive
    game=Path(os.environ['YSMIR_GAME_DATA'])
    for v in INPUTS:
        with archive(v) as z:
            save(OBJ/v.replace('.','')/MAIN_NAME,z.read(MAIN))
            if v=='1.7.1':
                pinned=json.loads((ROOT/'inputs/source-1.7.1.json').read_bytes())
                for n in z.namelist():
                    if n.startswith('Core/') and n not in (MAIN,'Core/Ysmir - Readme.txt'):
                        rel=Path(n).relative_to('Core')
                        if n.endswith('.pex'):
                            if rel.stem==SCRIPT: continue
                            source=PKG/'Source'/rel.with_suffix('.psc')
                            assert sha(source.read_text('utf8').encode())==pinned[source.name]
                        save(PKG/rel,z.read(n))
                    elif n.startswith('Optional/'):
                        if n==USSEP:
                            (PKG/'USSEP').mkdir(parents=True,exist_ok=True)
                            save(OBJ/'171'/Path(n).name,z.read(n))
                        else:
                            save(PKG/'Illusion'/Path(n).name,z.read(n))
    art={a['path']:sha((PKG/a['path']).read_bytes()) for a in json.loads((ROOT/'reports/assets.json').read_bytes()) if '/ysmir/fury/' in a['path']}
    save(OBJ/'fury-art/files.json',json.dumps(art).encode())
    misc=Archive(game/'Skyrim - Misc.bsa')
    pex=ROOT/'inputs/quest-interface/dlc1vqdragonscript.pex'
    save(pex,misc.read('scripts/'+pex.name))
    decompile(pex,pex.parent)
    mesh='meshes/dlc02/dungeons/apocrypha/respec/aporespecillusion.nif'
    save(OBJ/'aporespecillusion.nif',Archive(game/'Skyrim - Meshes0.bsa').read(mesh))

def scripts(bce):
    src=PKG/'Source/Scripts'
    for name in (SCRIPT,'DLC2MiraakAltarActivator'):
        compile_script(src/(name+'.psc'),PKG/'Scripts')
    for pex in (PKG/'Scripts').glob('*.pex'): decompile(pex,ROOT/'verify-decompiled')
    for name in sorted(SCALED):
        out=OBJ/'fixed'/ (name+'.psc')
        save(out,unscaled(name,(src/out.name).read_text('utf8')).encode())
        decompile(compile_script(out,out.parent),out.parent/'check')
    if bce:
        sys.path.insert(0,str(ROOT/'patches/bce-shout-models'))
        from archive import Archive
        folder=OBJ/'academy'
        m='kgBard_ChantManager'
        a=Archive(Path(os.environ['YSMIR_GAME_DATA'])/'kinggathcreations_bard.bsa')
        save(folder/(m+'.pex'),a.read('scripts/'+m+'.pex'))
        subprocess.run([Path(os.environ['YSMIR_COMPILER']).with_name('PapyrusAssembler.exe'),m,'-D','-Q'],cwd=folder,check=True)
        assert re.search(r'\.property\s+irecordingset\s+int\s+auto\b',(folder/(m+'.disassemble.pas')).read_text().lower())
        save(folder/(m+'.psc'),b'Scriptname kgBard_ChantManager extends Quest\nInt Property iRecordingSet Auto\n')
        psc=folder/(SCRIPT+'.psc')
        main=(src/psc.name).read_text('utf8')
        original='        Actor player = GetActorReference()\n        player.SetVoiceRecoveryTime(5.0 * player.GetActorValue("ShoutRecoveryMult"))'
        replacement='''        kgBard_ChantManager chants = Game.GetFormFromFile(0x01FFD7, "kinggathcreations_bard.esm") as kgBard_ChantManager
        If !chants || chants.iRecordingSet < 0
            Actor player = GetActorReference()
            player.SetVoiceRecoveryTime(5.0 * player.GetActorValue("ShoutRecoveryMult"))
        EndIf'''
        assert main.count(original)==1
        save(psc,main.replace(original,replacement).encode())
        decompile(compile_script(psc,folder),folder/'check')

def record_build():
    from audit_release import records
    path=ROOT/'reports/build.json'
    b=json.loads(path.read_bytes())
    raw=(PKG/MAIN_NAME).read_bytes()
    allr=records(raw)
    b.update(ussepPatchSHA256=sha((PKG/'USSEP'/Path(USSEP).name).read_bytes()).upper(),
             sha256=sha(raw).upper(),records=len(allr)-1,newRecords=sum(k>>24==4 for k in allr),bytes=len(raw),
             baseline=INPUTS,version='2.0.0',configuration='All five enabled')
    save(path,json.dumps(b,indent=2).encode())
    save(ROOT/'reports/stable-formids.json',(ROOT/'inputs/stable-formids.json').read_bytes())

if __name__=='__main__':
    if '--report' in sys.argv:
        record_build()
    else:
        prepare()
        scripts('--bce' in sys.argv)
