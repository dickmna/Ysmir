"""Local-only animated comparison. Requires the same cache and ZIP as summit_compare.
Render native time-controller curves, animated water UVs and billboard glints.
Projection, bloom and colour transfer remain offline approximations.
"""
import math, bisect, json, os, sys, hashlib, subprocess, time
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
import summit_compare as sc
from summit_compare import unpack, U32, shape, mesh, triangles, bitmap, sample, draw_shape, lightpass
from summit_compare import CACHE, DST, ZIP, text, BG, MINT, WHITE, DIM, BRASS, RULE

F=25 if "--webp" in sys.argv else 20
S=480
P=S/180.
PAIR=('dragonborn','enchanting')
RING=('alteration','sorcery','enchanting','smithing','dragonborn')
META=json.loads((DST/'summit-projection.json').read_bytes())
assert META['package']==hashlib.sha256(ZIP.read_bytes()).hexdigest()
SLOTS=META['positions']
OUT='Ysmir-2.0.0-'
def groups(buf,off=0):
    count,kind=unpack('2I',buf,off)
    assert count>0 and kind in [1,2]
    off+=8
    stride=kind*8
    return [unpack('2f' if kind==1 else '4f',buf,off+i*stride) for i in range(count)],off+count*stride

def at(keys,t):
    j=bisect.bisect_right(keys,(t,float('inf')))
    if j==0 or j==len(keys):return keys[0 if j==0 else -1][1]
    a,b=keys[j-1:j+1]
    f=(t-a[0])/(b[0]-a[0])
    if len(a)==2:return a[1]+(b[1]-a[1])*f
    # Outgoing tangent on the first key and incoming tangent on the next.
    return a[1]+(b[1]-a[1])*f*f*(3-2*f) + f*(1-f)*((1-f)*a[3]-f*b[2])

def clock(ctrl,t):
    _,flags,hz,phase,lo,hi=unpack('iH4f',ctrl)
    x=t*hz+phase
    cycle=(flags>>1)&3
    if cycle==2:return min(hi,max(lo,x))
    if cycle==1:return hi-abs((x-lo)%(2*(hi-lo))-(hi-lo))
    assert cycle==0
    return lo+(x-lo)%(hi-lo)

def channels(n,prop):
    c=U32(n.blocks[prop],8)
    out={}
    while c!=0xffffffff:
        b=n.blocks[c]
        nxt,flags,freq,phase,t0,t1,target,ip,ch=unpack('IH4fIII',b)
        assert target==prop and ch not in out
        d=n.blocks[U32(n.blocks[ip],4)]
        keys,end=groups(d)
        assert len(d)==end and t0==keys[0][0] and t1==keys[-1][0]
        out[ch]=(b,keys)
        c=nxt
    return out

def value(src,t):
    ctrl,keys=src
    return at(keys,clock(ctrl,t))

def rotations(n):
    k,=n.indices('NiTransformController')
    c=n.blocks[k]
    data=n.blocks[U32(n.blocks[U32(c,26)],32)]
    assert unpack('2I',data)==(1,4)
    axes=[]; pos=8
    for _ in range(3):
        curve,pos=groups(data,pos)
        axes.append(curve)
    assert unpack('2I',data,pos)==(0,0)
    return c,axes

def matrix(t,rot):
    c,axes=rot
    local=clock(c,t)
    x,y,z=[at(keys,local) for keys in axes]
    a,b=math.cos(x),math.sin(x)
    d,e=math.cos(y),math.sin(y)
    f,g=math.cos(z),math.sin(z)
    return np.array([[1,0,0],[0,a,-b],[0,b,a]])@np.array([[d,0,e],[0,1,0],[-e,0,d]])@np.array([[f,-g,0],[g,f,0],[0,0,1]])

# Project all triangles of the nine annuli once. Retain every contributing
# fragment with its own UV and weight, including overlaps at different depths.
class Ripples:
    def __init__(self):
        n=mesh('dragonborn'); k=shape(n,'g_ripples')
        v,faces,m=triangles(n,k)
        self.uv=channels(n,U32(n.blocks[k],92))
        assert set(self.uv)=={6,8}
        self.period=self.uv[6][1][-1][0]/self.uv[6][1][-1][1]
        assert abs(self.period*F-4*F)<.2
        for key in RING[:-1]:
            other=mesh(key); j=shape(other,'g_ripples')
            assert other.blocks[j][116:]==n.blocks[k][116:]
            ch=channels(other,U32(other.blocks[j],92))
            assert all(ch[c][1]==self.uv[c][1] for c in self.uv)
        self.map=np.ascontiguousarray(bitmap(m.source)[:,:,0])
        assert self.map.shape==(256,256)
        p=m.parameters
        gradient=sample(bitmap(m.gradient),np.linspace(.0,1.,4096).clip(.01,.99),np.full(4096,.5))
        self.lut=(gradient[:,:3]*gradient[:,3:]*p[5:8]*p[8]*p[9]*.62).astype('f')
        assert np.all(v[:,5]==v[:,6]) and np.all(v[:,5]==v[:,7])
        ny=np.array([n.blocks[k][116+32*j+21]/127.5-1 for j in range(len(v))])
        screen=v[:,[0,2]]*[P,-P]+S/2-.5
        props=np.c_[v[:,3:6],ny]
        frags=[]
        for face in faces:
            tri=screen[face]
            a,b,c=tri; e=b-a; f=c-a; den=e[0]*f[1]-e[1]*f[0]
            if abs(den)<1e-6:continue
            l,u=np.ceil(tri.min(0)).astype(int); r,d=np.floor(tri.max(0)).astype(int)
            yy,xx=np.mgrid[u:d+1,l:r+1]
            q=((xx-a[0])*f[1]-(yy-a[1])*f[0])/den
            w=((yy-a[1])*e[0]-(xx-a[0])*e[1])/den
            ok=(q>=-1e-6)&(w>=-1e-6)&(q+w<=1.000001)
            if not ok.any():continue
            q=q[ok]; w=w[ok]
            uv=np.c_[1-q-w,q,w]@props[face]
            weight=uv[:,2]*np.clip((abs(uv[:,3])-p[2])/(p[1]-p[2]),0,1)
            frags.append(np.c_[yy[ok]*S+xx[ok],uv[:,:2],weight][weight>.0001])
        ids,u,v,w=np.concatenate(frags).T
        self.ids=ids.astype('i')
        self.x=(u*256-.5).astype('f')
        self.y=(v*256-.5).astype('f')
        self.weights=w.astype('f')

    def render(self,t):
        x=self.x+value(self.uv[6],t)*256
        y=self.y+value(self.uv[8],t)*256
        a=np.floor(x);b=np.floor(y)
        i=a.astype('i')&255; j=b.astype('i')&255
        f=x-a;g=y-b
        im=self.map
        nxt=(i+1)&255; row=(j+1)&255
        h=((1-f)*im[j,i]+f*im[j,nxt])*(1-g)+((1-f)*im[row,i]+f*im[row,nxt])*g
        values=self.lut[np.rint(h*4095).astype('i')]*self.weights[:,None]
        return np.stack([np.bincount(self.ids,weights=v,minlength=S*S) for v in values.T],-1).astype('f').reshape(S,S,3)


def ink(n,i,mode='crest',pos=None):
    box,rgba=draw_shape(n,i,mode,pos)
    return box,rgba[:,:,:3]*rgba[:,:,3:]

class Emblem:
    def __init__(self,key):
        self.key=key
        n=mesh(key)
        self.rot=rotations(n)
        box,col=ink(n,shape(n,'cimage'))
        paint=np.zeros((S,S,3),'f')
        paint[box]=col
        self.paint=paint+lightpass(paint,P*1.25)*.24+lightpass(paint,P*4.5)*.15
        self.stars=[]
        for i in n.indices('NiBillboardNode'):
            if not n.name(i).startswith('BillboardStar'):continue
            local=unpack('3f',n.blocks[i],16)
            layers=[]
            for j in unpack('3I',n.blocks[i],76):
                b,col=ink(n,j,'spark',(0.,0.,0.))
                curves=channels(n,U32(n.blocks[j],92))
                assert set(curves) in ({0},{0,5})
                p=triangles(n,j)[2].parameters
                factors=[(c,p[9 if k==0 else 8]) for k,c in curves.items()]
                layers.append((b,col,factors))
            self.stars.append((local,layers))
        assert len(self.stars)==6
        self.points=np.array([p for p,_ in self.stars])

    def projected(self,t):
        return self.points@matrix(t,self.rot).T

    def render(self,t,water,scene):
        # The billboards face the observer after world-space rotation.
        # Only the star anchors move. Each star has three separate draw calls.
        coords=self.projected(t)
        if scene:
            radius,angle=SLOTS[self.key]
            yaw=math.radians(angle-SLOTS['dragonborn'][1])
            dx=(coords[:,0]*math.cos(yaw)+coords[:,1]*math.sin(yaw))
            depth=coords[:,1]*math.cos(yaw)-coords[:,0]*math.sin(yaw)
            factor=(radius*math.cos(yaw))/(radius*math.cos(yaw)+depth)
            offsets=np.c_[(dx-depth*math.tan(yaw))*factor,coords[:,2]*factor]
        else:
            offsets=coords[:,[0,2]]
        pad=S//4
        lights=np.zeros((2*pad,2*pad,3),np.float32)
        for (_,layers),xy in zip(self.stars,offsets):
            u,v=xy*[P,-P]
            x,y=math.floor(u),math.floor(v)
            f=u-x; g=v-y
            for b,col,factors in layers:
                x0=b[1].start+x-pad; y0=b[0].start+y-pad
                w=math.prod(value(c,t)/ref for c,ref in factors)
                h,l=col.shape[:2]
                for ox,oy,a in [(0,0,(1-f)*(1-g)),(1,0,f*(1-g)),(0,1,(1-f)*g),(1,1,f*g)]:
                    k=x0+ox;j=y0+oy
                    lights[j:j+h,k:k+l]+=col*(a*w)
        pic=self.paint+water
        pic[pad:3*pad,pad:3*pad]+=lights+lightpass(lights,1.25*P)*.24+lightpass(lights,4.5*P)*.15
        return pic

class Film:
    def __init__(self):
        sc.SIZE=S;sc.PPU=P
        self.r=Ripples()
        self.icons={k:Emblem(k) for k in RING}
        self.span=3*self.r.period
        self.count=round(self.span*F)
        # Native reverse cycle on the controller. Centre the short GIF across
        # its return to the authored start pose, for a spatially continuous loop.
        self.turn=2*unpack('f',self.icons['dragonborn'].rot[0],18)[0]
        self.start=self.turn-self.span/2.
        self.rad=np.hypot(*(np.indices((S,S),dtype='f')+.5-S/2))/P
        edge=np.clip((90-self.rad)/26,0,1)
        self.mask=(edge*edge*(3-2*edge))[:,:,None]
        self.shadow=draw_shape(mesh('dragonborn'),shape(mesh('dragonborn'),'portalfade'),'fade')
        self.shade=np.ones((S,S,1),'f')
        self.shade[self.shadow[0]]-=self.shadow[1][:,:,3:]
        self.base=(np.array([.002,.007,.008],'f')+np.exp(-(self.rad/64)**2)[:,:,None]*np.array([.003,.028,.018],'f'))*self.shade
        self.tables={mode:self.design(mode) for mode in ('pair','ring')}
        self.tone=np.rint(255*np.power(1-np.exp(-np.linspace(0,8,65536)*1.35),1/1.82)).astype('uint8')
        self.water_cache={}
        self.sky=(np.array([7,20,21],'f')/255)**1.82
        self.sky=-np.log(1.-self.sky)/1.35

    def design(self,mode):
        pair=mode=='pair'
        w,h=(960,544) if pair else (1260,518)
        coords={}
        front='dragonborn'
        if pair:
            coords={k:(246+468*i,228,S) for i,k in enumerate(PAIR)}
        else:
            focus=1030.
            for k in RING:
                d,a=SLOTS[k]
                phi=math.radians(a-SLOTS[front][1])
                coords[k]=(round(w/2+focus*math.tan(phi)),224,round(180*focus/(d*math.cos(phi))))
        im,pen=sc.panel(w,h)
        # The labels stay still even where the foreground glow falls over the outer ring.
        for k,(x,y,sz) in coords.items():
            name=sc.ZH[sc.KEYS.index(k)]
            txt='Ysmir 2.0.0' if k==front else 'Constellations' if k=='sorcery' else 'Dragonborn DLC'
            color=MINT if k==front else WHITE
            text(pen,(x,h-64),name,27 if pair else 23,color,'bold','mm')
            text(pen,(x,h-26),txt,17 if pair else 15,DIM,'en','mm')
        if pair:
            pen.line((480,112,480,330),fill=RULE)
            pen.polygon([(480,210),(484,221),(480,232),(476,221)],fill=RULE)
        return im,coords

    def tick(self,j):
        return self.start+self.span*j/self.count

    def water(self,j):
        # MagicCausticTile scrolls five complete tiles per 19.9667 s.
        q=j%(self.count//3)
        if q not in self.water_cache:
            self.water_cache[q]=self.base+self.r.render(self.tick(q))
        return self.water_cache[q]

    def render(self,j,mode,seconds=None):
        blank,coords=self.tables[mode]
        bg=blank.copy()
        t=self.tick(j) if seconds is None else seconds
        water=self.water(j) if seconds is None else self.base+self.r.render(t)
        for key,(x,y,d) in coords.items():
            pic=self.icons[key].render(t,water,mode=='ring')
            l=x-d//2; u=y-d//2
            color=pic*self.mask + self.sky*(1-self.mask)
            if mode=='ring' and key=='dragonborn':
                under=bg.crop((l,u,l+d,u+d)).resize((S,S),Image.Resampling.BILINEAR)
                linear=np.power(np.asarray(under,'f')/255,1.82)
                linear=-np.log(np.maximum(1.-linear,.0001))/1.35
                color+=np.maximum(0,linear-self.sky)*self.shade
            idx=np.minimum(color*8192+.5,65535).astype('uint16')
            layer=Image.fromarray(self.tone[idx])
            if d!=S:layer=layer.resize((d,d),Image.Resampling.LANCZOS)
            bg.paste(layer,(l,u))
        return bg


def compact(film,mode):
    # Stream frames into libwebp so the long sequence fits in working memory.
    from PIL import _webp
    output=DST/(OUT+'motion-'+mode+'.webp')
    size=film.tables[mode][0].size
    enc=_webp.WebPAnimEncoder(size,0xff071415,0,False,3,5,False,False)
    for i in range(film.count):
        pic=film.render(i,mode)
        if i%75==0:print(mode,i,flush=True)
        enc.add(pic.getim(),round(i*film.span*1000/film.count),False,88.,100,4)
    enc.add(None,round(film.span*1000),False,88.,100,0)
    output.write_bytes(enc.assemble(b'',b'',b''))
    print(mode,output.stat().st_size,flush=True)

def export(mode):
    film=Film()
    if "--webp" in sys.argv:return compact(film,mode)
    t0=time.perf_counter()
    w,h=film.tables[mode][0].size
    gif=DST/(OUT+'motion-'+mode+'.gif')
    args=[os.getenv('FFMPEG','ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
          '-s',f'{w}x{h}','-r',str(F),'-i','pipe:0','-filter_complex',
          'split[a][b];[a]palettegen=stats_mode=full:reserve_transparent=1[pal];[b][pal]paletteuse=dither=none:diff_mode=rectangle',
          '-loop','0','-final_delay',str(round(100*film.span)-(film.count-1)*(100//F)),str(gif)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for i in range(film.count):
            frame=film.render(i,mode)
            if i%60==0:
                print(mode,i,round(time.perf_counter()-t0,2),flush=True)
                frame.save(CACHE/f'frame-{mode}-{i}.png')
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('GIF encoding failed')
    print(mode,gif.stat().st_size,round(time.perf_counter()-t0,2),flush=True)

if __name__=='__main__':
    for mode in [a for a in sys.argv[1:] if a!='--webp'] or ('pair','ring'):
        assert mode in ('pair','ring')
        export(mode)
