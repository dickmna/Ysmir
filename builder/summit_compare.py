"""Orthographic mesh/material and plan-view distance comparison for local QA.
Supply the local Respec models and effect maps with --collect before rendering.
The ZIP remains the sole source of Ysmir's mesh, DDS and placement.
"""
import json, sys, os, math, struct, re, hashlib
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'patches/bce-shout-models')]
from models import Nif,Shader,unpack
from verify import read_records,field,U32,subrecords
GAME=Path(os.environ['YSMIR_GAME_DATA'])
CACHE=ROOT/'dist/work/crest'
DST=ROOT/'reports'
ZIP=ROOT/'dist/Ysmir - Shout System Overhaul v2.0.0 - FOMOD.zip'
KEYS='illusion conjuration destruction restoration alteration enchanting smithing heavyarmor block twohanded onehanded archery lightarmor sneak lockpicking pickpocket speech alchemy athletics handtohand sorcery dragonborn'.split()
ZH='幻术 召唤 毁灭 恢复 变化 附魔 锻造 重甲 格挡 双手 单手 箭术 轻甲 潜行 开锁 扒窃 口才 炼金 运动 徒手 巫术 龙裔'.split()
def collect():
    from archive import Archive
    CACHE.mkdir(parents=True,exist_ok=True)
    a=Archive(GAME/'Skyrim - Meshes0.bsa')
    for s in KEYS[:-1]:
        name=f'aporespec{s}.nif'
        raw=a.read('meshes/dlc02/dungeons/apocrypha/respec/'+name) if s in KEYS[:18] else (GAME/'meshes/Constellations/Apocrypha'/name).read_bytes()
        (CACHE/name).write_bytes(raw)
    (CACHE/'cnsatlas.dds').write_bytes((GAME/'textures/Constellations/RespecConstellationImages.dds').read_bytes())
    tex=Archive(GAME/'Skyrim - Textures4.bsa')
    (CACHE/'respecconstellationimages.dds').write_bytes(tex.read('textures/dlc02/effects/respecconstellationimages.dds'))
    collect_fx()

def collect_fx():
    from archive import Archive
    CACHE.mkdir(parents=True,exist_ok=True)
    fx=Archive(GAME/'Skyrim - Textures5.bsa')
    for path in ['interface/intperkstars01','effects/gradients/gradintstars',
                 'effects/fxbrightfash01','effects/magiccaustictile','effects/gradients/gradillusion01']:
        (CACHE/(Path(path).name+'.dds')).write_bytes(fx.read('textures/'+path+'.dds'))

if '--collect' in sys.argv or '--collect-fx' in sys.argv:
    if '--collect' in sys.argv: collect()
    else: collect_fx()
    sys.exit(0)

import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
if '--installer' in sys.argv:
    ysmr=(ROOT/'package/meshes/ysmir/summit/dragonborn.nif').read_bytes()
    atlas=(ROOT/'package/textures/ysmir/summit/dragonborn.dds').read_bytes()
else:
    with ZipFile(ZIP) as z:
        ysmr=z.read('Exchange/meshes/ysmir/summit/dragonborn.nif')
        atlas=z.read('Exchange/textures/ysmir/summit/dragonborn.dds')
        plugin=z.read('Variants/F/Ysmir - Shout System Overhaul.esp')
    art=json.loads((DST/'readback-2.0.0.json').read_bytes())['art']
    assert hashlib.sha256(atlas).hexdigest()==art['texture']
    assert hashlib.sha256(ysmr).hexdigest()==art['mesh']

def placements():
    base=(GAME/'Dragonborn.esm').read_bytes()
    dirs={}
    for m in re.finditer(rb'REFR....\x00\x0c\x00\x00.\x9d\x03\x02',base,re.S):
        pos=m.start()
        fid=U32(base,pos+12)&0xffffff
        if not 0x39d87<=fid<=0x39d98: continue
        data=dict(subrecords(base[pos+24:pos+24+U32(base,pos+4)]))
        dirs[fid]=unpack('6f',data['DATA'])
    assert len(dirs)==18
    table='smithing heavyarmor block twohanded onehanded archery lightarmor sneak lockpicking pickpocket speech alchemy illusion conjuration destruction restoration alteration enchanting'.split()
    slots={0x39d87+i:key for i,key in enumerate(table)}
    slots.update({0x143:'athletics',0x144:'handtohand',0x145:'sorcery'})
    for r in read_records(GAME/'ConstellationsNewSkills.esp'):
        if r['tag']=='REFR' and r['flags']==0xc00 and (r['fid']&0xffffff) in slots:
            dirs[r['fid']&0xffffff]=unpack('6f',field(r,'DATA'))
    assert len(dirs)==21
    center=dirs[0x39d98][:2]
    out={}
    for k,(x,y,z,rx,ry,angle) in dirs.items():
        assert math.dist((x,y),center)<.01
        out[slots[k]]=[712,math.degrees(angle)]
    from audit_release import records
    x,y,z,rx,ry,angle=unpack('6f',field(records(plugin)[0x40009fe],'DATA'))
    out['dragonborn']=[math.dist((x,y),center),math.degrees(angle)]
    return out

@lru_cache(None)
def mesh(key):
    return Nif(ysmr if key=='dragonborn' else (CACHE/f'aporespec{key}.nif').read_bytes())
@lru_cache(None)
def bitmap(name):
    if name.endswith('dragonborn.dds'):src=BytesIO(atlas)
    elif 'constellations\\' in name.lower():src=CACHE/'cnsatlas.dds'
    else:src=CACHE/Path(name.lower()).name
    return np.asarray(Image.open(src).convert('RGBA'),dtype=np.float32)/255

def sample(tex,u,v):
    h,w,_=tex.shape
    x=u*w-.5; y=v*h-.5
    i=np.floor(x).astype('i'); j=np.floor(y).astype('i')
    fx=(x-i)[:,None]; fy=(y-j)[:,None]
    return (tex[j%h,i%w]*(1-fx)+tex[j%h,(i+1)%w]*fx)*(1-fy)+(tex[(j+1)%h,i%w]*(1-fx)+tex[(j+1)%h,(i+1)%w]*fx)*fy

def shape(n,prefix):
    return next(i for i in n.indices('BSTriShape') if n.name(i).lower().startswith(prefix))
def triangles(n,i):
    b=n.blocks[i]
    fmt,nt,nv,size=unpack('QHHI',b,100)
    stride=(fmt&15)*4
    assert stride in [28,32] and size==nt*6+nv*stride
    vertices=[]
    for j in range(nv):
        off=116+stride*j
        x,y,z,u,v=unpack('3f4x2e',b,off)
        color=unpack('4B',b,off+28) if stride==32 else (255,)*4
        vertices.append([x,y,z,u,v,*[c/255 for c in color]])
    tris=np.frombuffer(b,dtype='<u2',offset=116+stride*nv,count=3*nt).reshape(-1,3)
    prop=Shader.read(n.blocks[unpack('I',b,92)[0]])
    return np.asarray(vertices),tris,prop

# Rasterise the actual BSTriShape vertices and UV triangles. Render the billboard
# head-on in local XZ. Add the separate quad glints only when that model has them.
SIZE=720
PPU=SIZE/180
def draw_shape(n,i,mode='crest',anchor=None):
    verts,faces,mat=triangles(n,i)
    p=mat.parameters
    v=verts[:,:3].copy()
    if mode=='ripple':
        normals=np.array([unpack('3B',n.blocks[i],116+j*32+20) for j in range(len(verts))])/127.5-1
        verts=np.column_stack([verts,normals])
    if anchor is not None:
        b=n.blocks[i]
        m=np.array(unpack('9f',b,28)).reshape(3,3)
        v=v@m.T*unpack('f',b,64)[0]+unpack('3f',b,16)
        x=v[:,0]+anchor[0]
        z=v[:,1]+anchor[2]
    else:
        x,z=v[:,0],v[:,2]
    screen=np.stack((SIZE/2+x*PPU-.5,SIZE/2-z*PPU-.5),axis=-1)
    left,top=np.maximum([0,0],np.floor(screen.min(axis=0)).astype(int))
    right,bottom=np.minimum([SIZE,SIZE],np.ceil(screen.max(axis=0)).astype(int)+1)
    screen-=[left,top]
    canvas=np.zeros((bottom-top,right-left,4),np.float32)
    tex=bitmap(mat.source) if mat.source else None
    for face in faces:
        a,b,c=screen[face]
        e=b-a; f=c-a; det=e[0]*f[1]-e[1]*f[0]
        if abs(det)<.00001:continue
        lo=np.ceil(np.min(screen[face],0)).astype(int); hi=np.floor(np.max(screen[face],0)).astype(int)
        yy,xx=np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        bb=((xx-a[0])*f[1]-(yy-a[1])*f[0])/det
        cc=((yy-a[1])*e[0]-(xx-a[0])*e[1])/det
        ok=(bb>=-1e-6)&(cc>=-1e-6)&(bb+cc<=1.000001)
        if not ok.any():continue
        u1=bb[ok]; u2=cc[ok]
        attr=np.column_stack([1-u1-u2,u1,u2])@verts[face]
        U,V=attr[:,3:5].T
        col=attr[:,5:9].copy()
        if tex is not None:
            rgba=sample(tex,U,V)
            if mode=='ripple':
                rgba=sample(bitmap(mat.gradient),np.clip(rgba[:,0],0.01,.99),np.full(len(U),.5))
                # Nine crossed annuli, attenuated by the effect material's view-angle settings.
                rgba[:,3]*=np.clip((np.abs(attr[:,10])-p[2])/(p[1]-p[2]),0.,1.)
            col*=rgba
        col[:,:3]*=np.array(p[5:8])*p[9]
        col[:,3]*=p[8]
        if mode=='ripple':
            canvas[yy[ok],xx[ok],:3]+=col[:,:3]*col[:,3:]
            canvas[yy[ok],xx[ok],3]=1
        else:
            canvas[yy[ok],xx[ok]]=col
    return (slice(top,bottom),slice(left,right)),canvas

def lightpass(img,radius):
    rgb=Image.fromarray(np.minimum(255,img*255).astype('uint8'))
    return np.array(rgb.filter(ImageFilter.GaussianBlur(radius)),np.float32)/255

@lru_cache(None)
def shared_fx():
    n=mesh('dragonborn')
    box,rgba=draw_shape(n,shape(n,'portalfade'),'fade')
    dark=np.ones((SIZE,SIZE,1),np.float32)
    dark[box]-=rgba[:,:,3:]
    box,rgba=draw_shape(n,shape(n,'g_ripples'),'ripple')
    edge=np.zeros((SIZE,SIZE,3),np.float32)
    edge[box]=rgba[:,:,:3]*rgba[:,:,3:]
    return dark,edge

def glyph(key,fx=True):
    n=mesh(key)
    box,rgba=draw_shape(n,shape(n,'cimage'))
    crest=np.zeros((SIZE,SIZE,3),np.float32)
    crest[box]=rgba[:,:,:3]*rgba[:,:,3:]
    mask=crest[:,:,1]>.22
    yy,xx=np.where(mask)
    dims=[round(np.ptp(xx)/PPU,1),round(np.ptp(yy)/PPU,1)]
    a=np.indices((SIZE,SIZE),dtype='f')+.5-SIZE/2
    radius=np.sqrt(np.sum(a*a,axis=0))/PPU
    bg=np.array([.002,.007,.008],np.float32)+np.exp(-(radius/64)**2)[:,:,None]*np.array([.003,.028,.018],np.float32)
    stars=np.zeros_like(crest)
    if fx:
        dark,edge=shared_fx()
        bg=bg*dark+edge*.62
        for i in n.indices('NiBillboardNode'):
            if not n.name(i).lower().startswith('billboardstar'):continue
            at=unpack('3f',n.blocks[i],16)
            count,=unpack('I',n.blocks[i],72)
            for k in unpack(f'{count}I',n.blocks[i],76):
                b,col=draw_shape(n,k,'spark',at)
                stars[b]+=col[:,:,:3]*col[:,:,3:]
        crest+=stars
    radiance=bg+crest+lightpass(crest,5)*.24+lightpass(crest,18)*.15
    srgb=np.power(1-np.exp(-radiance*1.35),1/1.82)
    layer=np.clip(np.rint(srgb*255),0,255).astype(np.uint8)
    # Coverage mask is for the preview compositor alone. It leaves space around neighbouring billboards.
    coverage=np.clip((90-radius)/26,0,1)
    return Image.fromarray(np.dstack((layer,np.rint(coverage*255).astype('uint8')))),dims

EN='Illusion|Conjuration|Destruction|Restoration|Alteration|Enchanting|Smithing|Heavy Armor|Block|Two-Handed|One-Handed|Archery|Light Armor|Sneak|Lockpicking|Pickpocket|Speech|Alchemy|Athletics|Hand-to-Hand|Sorcery|Dragonborn'.split('|')
# All comparisons use the same camera exposure and color transfer.
BG='#071415'
WHITE='#e1f3eb'
MINT='#8cefd7'
DIM='#93b2ac'
BRASS='#dfc18d'
RULE='#264140'
@lru_cache(None)
def face(size,which):
    font={'en':'segoeui.ttf','bold':'msyhbd.ttc','cn':'msyh.ttc','caps':'bahnschrift.ttf'}[which]
    return ImageFont.truetype('C:/Windows/Fonts/'+font,size)

def text(pen,xy,msg,size=24,color=WHITE,style='cn',anchor='lm'):
    pen.text(xy,msg,font=face(size,style),fill=color,anchor=anchor)
def panel(w,h):
    dst=Image.new('RGB',(w,h),BG)
    return dst,ImageDraw.Draw(dst)

def stamp(bg,pic,x,y,diameter,mask=None):
    tile=pic.resize((diameter,diameter),Image.Resampling.LANCZOS)
    xy=(round(x-diameter/2),round(y-diameter/2))
    if mask is None:
        bg.paste(tile,xy,tile.getchannel('A'))
    else:
        # Draw overlapping light at its projected position against the outer row.
        x0,y0=xy
        room=bg.crop((x0,y0,x0+diameter,y0+diameter))
        scene=np.asarray(room,dtype='f')/255
        data=np.asarray(tile,dtype='f')/255
        a=data[:,:,3:]
        rgb=data[:,:,:3]
        grid=np.indices((diameter,diameter))+0.5-diameter/2
        dist=np.hypot(*grid)*180/diameter
        dark=.8*np.clip((67-dist)/(67-25.5),0,1)[:,:,None]
        floor=np.array([7,20,21])/255
        front=np.maximum(rgb**1.82-floor**1.82,0)*a
        back=scene**1.82*(1-dark)
        bg.paste(Image.fromarray((np.minimum(1,front+back)**(1/1.82)*255).astype('uint8')),xy)

def title(p,y,idx,label,hint,w=1780):
    text(p,(66,y),idx,28,BRASS,'caps')
    text(p,(129,y-1),label,33,WHITE,'bold')
    text(p,(w-66,y),hint,23,DIM,'cn','rm')

def boards(pics,slots):
    w=1780
    im,p=panel(w,1432)
    title(p,62,'01','同尺度对比','正面投影  /  三枚徽记采用相同缩放比例')
    for key,x in [('sorcery',330),('dragonborn',890),('enchanting',1450)]:
        stamp(im,pics[key],x,381,554)
        i=KEYS.index(key)
        text(p,(x,683),ZH[i],36,MINT if i==21 else WHITE,'bold','mm')
        text(p,(x,729),['Constellations','Ysmir 2.0.0','Dragonborn DLC'][['sorcery','dragonborn','enchanting'].index(key)],24,DIM,'en','mm')
    p.line((66,790,w-66,790),fill=RULE,width=2)
    title(p,852,'02','从环心看内外圈','按游戏坐标投影  /  内弧半径 400，外圈半径 712')
    focal=1360
    labels=[]
    for key in ['alteration','sorcery','enchanting','smithing','dragonborn']:
        radius,angle=slots[key]
        offset=math.radians(angle-slots['dragonborn'][1])
        x=round(w/2+focal*math.tan(offset))
        size=round(180*focal/(radius*math.cos(offset)))
        labels.append((x,key))
        stamp(im,pics[key],x,1118,size,mask=key=='dragonborn' or None)
    for x,k in labels:
        text(p,(x,1350),ZH[KEYS.index(k)],26,MINT if k=='dragonborn' else WHITE,'bold' if k=='dragonborn' else 'cn','mm')
    text(p,(890,1402),'本地模型与贴图离线渲染  ·  涟漪与星光为静态近似，未模拟场景光照、折射和游戏后处理',20,DIM,'cn','mm')
    im.save(DST/'summit-comparison.png')
    full,q=panel(2040,1860)
    text(q,(50,68),'异典之巅  /  22 座星座',40,WHITE,'bold')
    text(q,(1980,68),'同尺度正面投影    ·    离线渲染',25,DIM,'cn','rm')
    q.line((50,122,1990,122),fill=RULE,width=2)
    for i,k in enumerate(KEYS):
        if i<18:
            x=170+340*(i%6);y=302+396*(i//6)
        else:
            x={18:208,19:635,20:1062,21:1650}[i]
            y=1578
        stamp(full,pics[k],x,y,327)
        text(q,(x,y+167),ZH[i],29,MINT if i==21 else WHITE,'bold','mm')
        text(q,(x,y+207),EN[i],21,DIM,'en','mm')
    q.line((50,1355,1990,1355),fill=RULE,width=2)
    text(q,(629,1394),'CONSTELLATIONS',23,BRASS,'caps','mm')
    text(q,(1650,1394),'YSMIR  2.0.0',23,BRASS,'caps','mm')
    q.line((1300,1390,1300,1800),fill=RULE,width=2)
    full.save(DST/'summit-gallery.png')

def render():
    slots=placements()
    # Resolve each material through its actual glyph shape, independent of
    # character, load-order index or the shape's position in the NIF.
    palette={}
    for key in KEYS:
        model=mesh(key)
        verts,_,mat=triangles(model,shape(model,'cimage'))
        palette[key]=dict(rgb=[round(v*255) for v in mat.parameters[5:8]],
                          peakAlpha=round(float(verts[:,8].max())*255),
                          multiplier=mat.parameters[9])
        assert mat.parameters[5:10]==Shader.read(mesh('dragonborn').blocks[7]).parameters[5:10],key
    assert all(palette[k]==palette['dragonborn'] for k in KEYS[:18])
    pics={};dims={}
    for key in KEYS:
        pic,d=glyph(key)
        pics[key]=pic
        dims[key]=d
        print(key,d,flush=True)
    with ZipFile(ZIP) as z:
        assert installer_image(pics['dragonborn'])==z.read('fomod/dragonborn.png')
    boards(pics,slots)
    (DST/'summit-projection.json').write_text(json.dumps(dict(package=hashlib.sha256(ZIP.read_bytes()).hexdigest(),
        projection='Orthographic, 4 pixels/unit. Perspective spacing from ring centre. Static phase, approximate light and ripple. No game capture.',
        positions=slots,materials=palette,physicalBoundsAtGreen022=dims),indent=2),encoding='utf8')
    viewer(pics,slots)
    return pics,slots


def viewer(pics,slots):
    import base64
    rows=[]
    for i,k in enumerate(KEYS):
        b=BytesIO()
        pics[k].save(b,format='WEBP',quality=96,method=5)
        rows.append(dict(name=ZH[i],en=EN[i],source=('Dragonborn DLC' if i<18 else 'Constellations' if i<21 else 'Ysmir 2.0.0'),
                         r=round(slots[k][0]),src='data:image/webp;base64,'+base64.b64encode(b.getvalue()).decode('ascii')))
    html="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>异典之巅 · 双龙与技能星座</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;background:#071415;color:#e3f3ed;font-family:'Microsoft YaHei',sans-serif;max-width:1280px;padding:clamp(16px,4vw,48px)}
header{display:flex;align-items:end;justify-content:space-between;gap:12px;flex-wrap:wrap}
small{font:500 14px 'Segoe UI',sans-serif;letter-spacing:2px;color:#d9bd87}
h1{font-size:clamp(22px,3vw,34px);letter-spacing:1px;margin:6px 0 0}
fieldset{display:flex;gap:6px;border:0;padding:0;margin:0}label{cursor:pointer;display:flex;align-items:center;font-size:15px;position:relative}
label input{position:absolute;opacity:0}label span,button{padding:9px 16px;border:1px solid #335354;border-radius:4px;color:#acccc4;background:#0d2222}
button{font:inherit;cursor:pointer}button:focus-visible,label input:focus-visible+span{outline:2px solid #d9bd87}
input:checked+span,button[aria-pressed=true]{color:#a7ffe0;background:#133e36;border-color:#65c7a6}
button:hover{border-color:#bce9dd}
main{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid #284746;border-bottom:1px solid #284746;margin:20px auto}
figure{margin:0 0 18px;text-align:center;min-width:0}figure:first-child{border-right:1px solid #284746}
div.frame{height:clamp(145px,min(42vw,49vh),540px);display:flex;align-items:center;justify-content:center}
img{width:100%;height:100%;object-fit:contain;display:block}
strong{font-size:clamp(20px,2.4vw,30px);color:#e4f6e8}figure:first-child strong{color:#8cefd7}
p{margin:7px auto;color:#a1bdb7;font-size:clamp(13px,1.3vw,16px);line-height:1.55}
section{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:12px 0}section div{width:142px;color:#d2bc93;font-size:15px}
footer{margin-top:24px;padding-top:12px;border-top:1px solid #284746}footer p{font-size:14px}
@media(max-width:700px){section div{width:100%}button,label span{padding:6px 9px}figure{padding:2px}main{margin:14px 0}}
</style>
<body><header><div><small>YSMIR  2.0.0　 /　 APOCRYPHA</small><h1>双龙与技能星座</h1></div>
<fieldset aria-label="对比方式"><label><input name="mode" type="radio" value="front" checked><span>同尺度</span></label>
<label><input name="mode" type="radio" value="near"><span>环心视角大小</span></label></fieldset></header>
<main><figure><div class="frame"><img id="a" alt="龙裔"></div><strong>龙裔</strong><p>Ysmir 2.0.0　·　内弧 400</p></figure>
<figure aria-live="polite"><div class="frame"><img id="b" alt=""></div><strong id="skill"></strong><p id="provider"></p></figure></main>
<p id="info"></p>
<section id="base"><div>原版技能</div></section><section id="extra"><div>Constellations</div></section>
<footer><p>对比使用本地 NIF 模型和 DDS 贴图。龙裔取自安装包。涟漪和星光取静态近似，未模拟场景光照、折射和游戏后处理。</p></footer>
<script>
const refs=__REFS__;
const id=x=>document.getElementById(x);
let i=20;
const buttons=refs.slice(0,21).map((obj,j)=>{
  const el=document.createElement('button');
  el.textContent=obj.name; el.title=obj.en;
  el.onclick=()=>{i=j;show()};
  id(j<18?'base':'extra').appendChild(el);
  return el;
});
id('a').src=refs[21].src;
function show(){
  const item=refs[i];
  const near=document.querySelector('input:checked').value==='near';
  id('b').src=item.src;
  id('b').alt=item.name;
  id('skill').textContent=item.name;
  id('provider').textContent=item.source+'　·　外圈 '+item.r;
  id('b').style.height=id('b').style.width=near?(refs[21].r/item.r*100)+'%':'100%';
  id('info').textContent=near?'按环心距离分别缩放，便于比较远近。两枚徽记并排显示，方位见内外圈对比图。':'同一距离、同一比例。选择右侧的对照星座。';
  buttons.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
}
document.querySelectorAll('input').forEach(el=>el.onchange=show);
show();
</script></body></html>"""
    (DST/'summit-viewer.html').write_bytes(html.replace('__REFS__',json.dumps(rows,ensure_ascii=False,separators=(',',':'))).encode())

def installer_image(pic):
    # Snapshot all six billboard stars at the same phase used in the gallery.
    stream=BytesIO()
    pic.convert('RGB').resize((640,640),Image.Resampling.LANCZOS).save(stream,format='PNG')
    return stream.getvalue()

if __name__=='__main__':
    if '--installer' in sys.argv:
        (DST/'dragonborn-preview.png').write_bytes(installer_image(glyph('dragonborn')[0]))
    else: render()
