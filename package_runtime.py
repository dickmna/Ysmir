"""Package the verified default and the other 15 main plugin variants."""
from build_release import *
from zipfile import ZIP_DEFLATED
DIST=ROOT/'dist'
OUT=DIST/'Ysmir - Shout System Overhaul v2.0.0 - FOMOD.zip'
ADDON=DIST/(BCE+'.zip')
ART=['meshes/ysmir/summit/dragonborn.nif','textures/ysmir/summit/dragonborn.dds']
EXCHANGE='Scripts/DLC2MiraakAltarActivator.pex'
README='Ysmir - Readme.txt'

def payload():
    meta=json.loads((ROOT/'reports/verification.json').read_bytes())
    assert meta['status']=='PASS' and meta['pluginSHA256']==sha((PKG/MAIN_NAME).read_bytes())
    files={}
    with archive('1.7.1') as z:
        for name in z.namelist():
            if name.startswith('Optional/'):
                files[name]=(PKG/'USSEP'/Path(name).name).read_bytes() if name==USSEP else z.read(name)
            if not name.startswith('Core/') or name==MAIN: continue
            path=Path(name).relative_to('Core')
            folder='Core'
            if path.stem.lower() in WALLS: folder='Walls'
            if path.stem in SCALED:
                folder='Scaled'
                files['Fixed/'+path.as_posix()]=(OBJ/'fixed'/path.name).read_bytes()
            data=(ROOT/'installer'/README if path.name==README else PKG/path).read_bytes()
            if path.name!=README and path.stem!=SCRIPT: assert data==z.read(name),name
            files[folder+'/'+path.as_posix()]=data
    patch='Ysmir - Immersive Illusion Spells Patch.esp'
    files['Optional/Official/'+patch]=(OBJ/patch).read_bytes()
    for name in ART+[EXCHANGE]:
        files['Exchange/'+name]=(PKG/name).read_bytes()
    for i in range(16):
        n=f'{i:X}/'+MAIN_NAME
        files['Variants/'+n]=(OBJ/'variants'/n).read_bytes()
    for n in ('info.xml','ModuleConfig.xml'):
        files['fomod/'+n]=(ROOT/'installer/fomod'/n).read_bytes()
    files['fomod/dragonborn.png']=(ROOT/'reports/dragonborn-preview.png').read_bytes()
    assert files['Variants/F/'+MAIN_NAME]==(PKG/MAIN_NAME).read_bytes()
    return files

def write(path,files):
    path.parent.mkdir(exist_ok=True,parents=True)
    with ZipFile(path,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()): z.writestr(name,data)
    with ZipFile(path) as z:
        assert len(z.infolist())==len(files)
        assert all(z.read(n)==data for n,data in files.items())
    print(path.name,path.stat().st_size,sha(path.read_bytes()))

if __name__=='__main__':
    files=payload()
    if '--summit-art-only' in sys.argv:
        with ZipFile(OUT) as z:
            assert set(files)==set(z.namelist())
            changed={name for name,value in files.items() if z.read(name)!=value}
            assert changed <= {'Exchange/'+ART[0], 'Exchange/'+ART[1], 'fomod/dragonborn.png'}, changed
    write(OUT,files)
    if '--bce' in sys.argv:
        write(ADDON,{f'{d}/{SCRIPT}.{ext}':(OBJ/'academy'/f'{SCRIPT}.{ext}').read_bytes()
                     for d,ext in [('Scripts','pex'),('Source/Scripts','psc')]})
