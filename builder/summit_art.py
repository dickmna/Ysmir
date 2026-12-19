"""Continuous twin-dragon crest for the Apocrypha reward billboard. No image input."""
from pathlib import Path
import math, struct, hashlib, sys
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'patches/bce-shout-models'))
from models import Nif,Shader,packed,unpack,mesh_header
N=1024
# Drawing coordinates use a 400-unit square. Each dragon and the centre arrow
# have a closed contour. The notched barbs do not touch the two tails.
dragon=[
    (104,2),
    (101,12,95,34,85,44), (80,50,78,43,73,43),
    (64,42,49,60,37,99), (31,96,23,99,22,112),
    (16,116,8,113,6,121), (4,127,7,133,8,139),
    (16,131,34,130,48,133), (72,136,82,151,87,186),
    (91,206,62,233,38,260), (35,264,36,272,26,273),
    (30,276,36,276,33,280), (31,282,27,281,26,279),
    (27,285,23,290,25,295), (29,294,32,296,33,301),
    (36,307,42,302,47,296),
    (44,308,37,312,29,313), (14,315,6,315,7,323),
    (8,332,13,331,25,330), (36,329,56,327,68,322),
    (76,319,78,312,75,303), (73,309,69,310,67,304),
    (65,300,67,296,70,291), (66,293,64,298,62,294),
    (56,284,83,276,90,286), (94,291,93,298,96,299),
    (103,281,118,276,135,293),
    (126,274,107,262,87,261), (98,249,110,233,119,213),
    (113,216,112,214,112,209), (113,155,115,119,53,102),
    (65,83,78,68,94,65), (94,61,93,58,98,54),
    (108,42,111,19,104,2)]
# The central shaft rises to y=207. The lower point descends between the two
# hooked tails. No separate stroke through the arrowhead or across the wings.
arrow_half=[
    (0,207), (1,210,4,212,4,216), (4,228,3.8,247,4,261),
    (4,264,5,267,6,268), (7,263,7,260,11,259),
    (12,257,12,251,13,248), (17,254,19,257,23.5,247),
    (24.5,258,23.5,270,18,278), (11,288,10,296,0,309)]

def bezier(path):
    out=[path[0]]
    for x1,y1,x2,y2,x3,y3 in path[1:]:
        x0,y0=out[-1]
        for j in range(1,49):
            t=j/48; u=1-t
            out.append((u**3*x0+3*t*u*u*x1+3*t*t*u*x2+t**3*x3,u**3*y0+3*t*u*u*y1+3*t*t*u*y2+t**3*y3))
    return out

def texture():
    mask=np.zeros((N,N),np.float32)
    scale=4
    outline=Image.new('L',(N*scale,N*scale))
    fill=Image.new('L',outline.size)
    side=bezier(dragon)
    tip=bezier(arrow_half)
    mirror=lambda curve:[(-x,y) for x,y in curve]
    for loop in [side,mirror(side),tip+mirror(tip[-2::-1])]:
        assert loop[0]==loop[-1]
        pts=[(round(N*scale*(.5+x/400)),round(N*scale*(.5+(y-166)/400))) for x,y in loop]
        ImageDraw.Draw(outline).line(pts,255,5*scale,joint='curve')
        ImageDraw.Draw(fill).polygon(pts,255)
    matte=outline.resize((N,N),Image.Resampling.LANCZOS)
    interior=fill.resize((N,N),Image.Resampling.LANCZOS)
    # Keep the existing coverage profile. White RGB lets the original effect
    # shader supply the entire hue, including at transparent mip boundaries.
    mask+=np.asarray(interior,dtype=np.float64)*(18/255)
    for spread,weight in [(15,135),(5,157),(1.05,188)]:
        field=matte.filter(ImageFilter.GaussianBlur(spread))
        mask+=np.asarray(field,dtype=np.float64)*(weight/255)
    return np.clip(mask,0,255).astype('uint8')

def dds(alpha):
    levels=int(math.log2(N))+1
    head=packed('31I',124,0x2100f,N,N,N*4,0,levels,*([0]*11),32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,0x401008,0,0,0,0)
    out=bytearray(b'DDS '+head)
    for level in range(levels):
        rgba=np.full((*alpha.shape,4),255,dtype=np.uint8)
        rgba[:,:,3]=alpha
        out.extend(rgba.tobytes())
        if len(alpha)>1:
            alpha=np.asarray(Image.fromarray(alpha).resize((len(alpha)//2,)*2,Image.Resampling.BOX))
    return out

def mesh():
    raw=(ROOT/'builder/obj/aporespecillusion.nif').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='6e317f1908bb5c7831fe47287a759a943fa3172931792bfc7ae1bd57e8773694'
    n=Nif(raw)
    n.names[0]='YSMR_DragonbornConstellation'
    # Move the visual and collision origin together. The stock object had an offset of 712 units.
    for i in [2,9,164,169,179]:
        b=n.blocks[i]
        x,y,z=unpack('3f',b,16)
        assert abs(y-712)<.001 and abs(z-65.785)<.001
        struct.pack_into('<3f',b,16,x,y-712,z-65.785)
    assert n.indices('bhkRigidBody')==[166] and abs(unpack('f',n.blocks[166],56)[0]-10.1727)<.001
    struct.pack_into('<3f',n.blocks[166],52,0,0,0)
    # The vanilla sphere has radius 48. Keep its original collision layer, rotation, weights and flags.
    b=n.blocks[6]
    assert mesh_header(b)==(34,45)
    # Sample opaque interior vertices from the stock illusion emblem.
    peak=max(b[116+31:116+45*32:32])
    assert peak==165
    panel=bytearray(b[:116])
    half=47
    struct.pack_into('<4f',panel,72,0,0,0,half*math.sqrt(2))
    struct.pack_into('<HHI',panel,108,2,4,140)
    for x,z,u,v in [(-half,-half,0,1),(half,-half,1,1),(half,half,1,0),(-half,half,0,0)]:
        panel+=packed('4f2e',x,0,z,1,u,v)+b[136:144]+bytes([255,255,255,peak])
    panel+=packed('6HI',0,1,2,2,3,0,0)
    assert mesh_header(panel)==(2,4)
    n.blocks[6]=panel
    mat=Shader.read(n.blocks[7])
    mat.source=r'textures\ysmir\summit\dragonborn.dds'
    n.blocks[7]=bytearray(mat.bytes())
    # Keep the complete native constellation animation, including the centre star.
    stars=[i for i in n.indices('NiBillboardNode') if n.name(i).startswith('BillboardStar')]
    assert stars==[14,39,64,89,114,139]
    assert unpack('7I',n.blocks[13],72)==(6,*stars)
    return n.bytes()

if __name__=='__main__':
    img=dds(texture())
    for sub,ext,data in [('textures','dds',img),('meshes','nif',mesh())]:
        p=ROOT/f'package/{sub}/ysmir/summit/dragonborn.{ext}'
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
