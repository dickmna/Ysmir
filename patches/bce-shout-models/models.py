"""Edit only named material, UV and particle fields on vanilla SSE shout models."""
from dataclasses import dataclass
from io import BytesIO
import math
import struct


MODEL_DIR = "ysmir/bce/inventory"
LAYOUT = 0x3b00007650408  # SSE full precision position, UV, normal, tangent, vertex RGBA.


def packed(fmt, *values):
    return struct.pack("<" + fmt, *values)


def unpack(fmt, data, pos=0):
    return struct.unpack_from("<" + fmt, data, pos)


def string(value):
    value = value.encode("ascii")
    return packed("I", len(value)) + value


class Nif:
    def __init__(self, raw):
        stream = BytesIO(raw)
        def read(fmt):
            return unpack(fmt, stream.read(struct.calcsize("<" + fmt)))
        def text():
            return stream.read(read("I")[0]).decode("ascii")
        self.version_line = stream.readline()
        version, endian, user, count, bs = read("IBIII")
        if (version, endian, user, bs) != (0x14020007, 1, 12, 100):
            raise ValueError("Expected a Skyrim Special Edition NIF")
        start = stream.tell()
        for _ in range(3):
            stream.read(read("B")[0])
        self.creator = raw[start:stream.tell()]
        self.types = [text() for _ in range(read("H")[0])]
        self.kinds = list(read(f"{count}H"))
        sizes = read(f"{count}I")
        names, _ = read("II")
        self.names = [text() for _ in range(names)]
        if read("I") != (0,):
            raise ValueError("Unexpected NIF groups")
        self.blocks = [bytearray(stream.read(size)) for size in sizes]
        if stream.read() != packed("II", 1, 0):
            raise ValueError("Expected a single scene root at index zero")

    def bytes(self):
        count = len(self.blocks)
        return b"".join([self.version_line, packed("IBIII",0x14020007,1,12,count,100), self.creator,
                         packed("H",len(self.types)), *(string(t) for t in self.types),
                         packed(f"{count}H",*self.kinds), packed(f"{count}I",*map(len,self.blocks)),
                         packed("II",len(self.names),max(map(len,self.names))),
                         *(string(t) for t in self.names), packed("I",0), *self.blocks, packed("II",1,0)])

    def indices(self, kind):
        return [i for i,k in enumerate(self.kinds) if self.types[k] == kind]

    def one(self, kind):
        index, = self.indices(kind)
        return index

    def name(self, i):
        return self.names[unpack("I",self.blocks[i])[0]]

    def append_block(self, kind, block):
        self.kinds.append(self.types.index(kind))
        self.blocks.append(bytearray(block))
        return len(self.blocks)-1

    def named(self, kind, name):
        index, = [i for i in self.indices(kind) if self.name(i) == name]
        return index


@dataclass
class Shader:
    prefix: bytes
    source: str
    parameters: list
    gradient: str

    @classmethod
    def read(cls, block):
        size, = unpack("I",block,36)
        end = 40+size
        n, = unpack("I",block,end+44)
        if len(block) != end+48+n:
            raise ValueError("Unexpected SSE effect shader layout")
        return cls(bytes(block[:36]),bytes(block[40:end]).decode("ascii"),
                   list(unpack("I10f",block,end)), bytes(block[end+48:]).decode("ascii"))

    def bytes(self):
        return self.prefix + string(self.source) + packed("I10f",*self.parameters) + string(self.gradient)


def mesh_header(block):
    if unpack("I",block,4) != (0,):
        raise ValueError("Expected an effect mesh without extra data")
    desc, triangles, vertices, size = unpack("QHHI",block,100)
    if desc != LAYOUT or size != vertices*32 + triangles*6 or len(block) != 120+size:
        raise ValueError("Unexpected SSE effect vertex layout")
    return triangles,vertices


def texture(path):
    return ("textures/"+path+".dds").replace("/","\\")


def materials(nif):
    shapes=nif.indices("BSTriShape")
    front,=[i for i in shapes if nif.name(i).startswith("Wisps") and nif.name(i).endswith(":1")]
    linked={unpack("I",nif.blocks[i],92)[0] for i in shapes}
    particle,=set(nif.indices("BSEffectShaderProperty"))-linked
    return unpack("I",nif.blocks[front],92)[0],particle


def tint_vertices(block, rgb, weight):
    tint=bytes.fromhex(rgb)
    _,vertices=mesh_header(block)
    for j in range(vertices):
        pos=116+32*j+28
        old=block[pos:pos+3]
        peak=max(old)
        block[pos:pos+3]=bytes(round((1-weight)*v+weight*peak*c/max(tint)) for v,c in zip(old,tint))


def pressure_shell(original):
    # A thin, open envelope follows the inventory cone. Continuous UVs let
    # a pair of pressure ridges travel from the narrow tail towards the mouth.
    sectors,rings=40,14
    vertices,indices,points=bytearray(),[],[]
    def unit(vec):
        length=math.sqrt(sum(v*v for v in vec))
        return tuple(v/length for v in vec)
    def encoded(value):
        return max(0,min(255,round(127.5+127.5*value)))
    for j in range(rings+1):
        t=j/rings
        for i in range(sectors+1):
            u=i/sectors
            theta=math.tau*u
            co,si=math.cos(theta),math.sin(theta)
            bend=math.sin(2*theta+.8+t*2.)
            radius=(11.+40.*t**.83)*(1.+.025*bend)
            x,y,z=radius*co,.763*radius*si,-81.+98.*t+2.2*bend
            norm=unit((co,si/.763,-.36))
            tangent=unit((-si,.763*co,0.))
            bit=(norm[1]*tangent[2]-norm[2]*tangent[1],norm[2]*tangent[0]-norm[0]*tangent[2],
                 norm[0]*tangent[1]-norm[1]*tangent[0])
            shade=round(241+12*bend)
            opacity=round(255*(math.sin(math.pi*t)**.65)*(.81+.18*math.cos(3*theta-t*3)))
            points.append((x,y,z))
            vertices.extend(packed("4f2e",x,y,z,bit[0],u,t+.038*bend))
            vertices.extend(bytes(encoded(v) for v in (*norm,bit[1],*tangent,bit[2])))
            vertices.extend(bytes((shade,shade,shade,opacity)))
            if i<sectors and j<rings:
                a=j*(sectors+1)+i
                b=a+sectors+1
                indices.extend((a,a+1,b,b,a+1,b+1))
    shape=bytearray(original[:116])
    center=(0.,0.,-32.)
    radius=max(math.dist(v,center) for v in points)
    struct.pack_into("<4f",shape,72,*center,radius)
    struct.pack_into("<HHI",shape,108,len(indices)//3,len(points),len(vertices)+2*len(indices))
    return shape+vertices+packed(f"{len(indices)}H",*indices)+original[-4:]


def add_wave_layer(nif, design, front):
    layer=design.layer
    original=nif.blocks[front]
    source_shader,alpha=unpack("II",original,92)
    prop=Shader.read(nif.blocks[source_shader])
    prototype=nif.blocks[unpack("I",prop.prefix,8)[0]]
    # Each surface has its own property, clocks and interpolators. Only the
    # immutable vertex layout and the parent wisp transform come from the donor.
    shader_id=nif.append_block("BSEffectShaderProperty",b"")
    next_id=-1
    tracks=[(var,((0.,0.),(period,distance))) for var,period,distance in
            zip((6,8),layer.drift,layer.travel)]
    if layer.pulse:
        tracks.append((0,layer.pulse))
    for var,keys in tracks:
        data_id=nif.append_block("NiFloatData",packed("II",len(keys),1)+b"".join(packed("2f",*k) for k in keys))
        interp=bytearray(nif.blocks[unpack("I",prototype,26)[0]])
        struct.pack_into("<I",interp,4,data_id)
        interp_id=nif.append_block("NiFloatInterpolator",interp)
        ctrl=bytearray(prototype)
        struct.pack_into("<i",ctrl,0,next_id)
        struct.pack_into("<2fIII",ctrl,14,0.,keys[-1][0],shader_id,interp_id,var)
        next_id=nif.append_block("BSEffectShaderPropertyFloatController",ctrl)
    prefix=bytearray(prop.prefix)
    struct.pack_into("<i",prefix,8,next_id)
    if not layer.gradient:
        struct.pack_into("<I",prefix,12,unpack("I",prefix,12)[0] & ~0x30)
    elif not layer.palette_alpha:
        struct.pack_into("<I",prefix,12,unpack("I",prefix,12)[0] & ~0x20)
    struct.pack_into("<4f",prefix,20,0.,0.,*layer.tile)
    prop.prefix=bytes(prefix)
    prop.source=texture(layer.texture or MODEL_DIR+"/"+design.key)
    prop.gradient=texture(layer.gradient) if layer.gradient else ""
    row,opacity,emission=layer.material
    prop.parameters[5:10]=[row,row,row,opacity,emission]
    nif.blocks[shader_id]=bytearray(prop.bytes())

    shape=pressure_shell(original) if layer.mapping=="pressure" else bytearray(original)
    name="YSMR_"+design.key+"_Wisps:1"
    struct.pack_into("<I",shape,0,len(nif.names))
    nif.names.append(name)
    struct.pack_into("<3f",shape,16,*layer.offset)
    struct.pack_into("<f",shape,64,unpack("f",original,64)[0]*layer.scale)
    alpha_id=nif.append_block("NiAlphaProperty",nif.blocks[alpha])
    struct.pack_into("<II",shape,92,shader_id,alpha_id)
    if layer.mapping in ("rise","helix"):
        _,vertices=mesh_header(shape)
        for j in range(vertices):
            at=116+32*j
            x,y,z=unpack("3f",shape,at)
            depth=(z+90.)/119.
            if layer.mapping=="rise":
                u,v=.5+x/147.+.13*depth,.5+y/112.
            else:
                u,v=unpack("2e",shape,at+16)
                u,v=u+.85*depth,v-.25*depth
            struct.pack_into("<2e",shape,at+16,u,v)
    shape_id=nif.append_block("BSTriShape",shape)
    parent=nif.blocks[nif.named("NiNode",nif.name(front).rsplit(":",1)[0])]
    at=72+4*unpack("I",parent,4)[0]
    count,=unpack("I",parent,at)
    if front not in unpack(f"{count}I",parent,at+4):
        raise ValueError("Could not attach the second wave to its native wisp node")
    end=at+4+4*count
    parent[end:end]=packed("I",shape_id)
    struct.pack_into("<I",parent,at,count+1)


def build_model(raw, design):
    nif=Nif(raw)
    wave_index,particle_index=materials(nif)
    wave=Shader.read(nif.blocks[wave_index])
    wave.source=texture(design.base_source or MODEL_DIR+"/"+design.key)
    wave.gradient=texture(design.gradient)
    wave.prefix=wave.prefix[:28]+packed("2f",*design.tile)
    row,alpha,emission=design.material
    wave.parameters[5:10]=[row,row,row,alpha,emission]
    nif.blocks[wave_index]=bytearray(wave.bytes())

    # Match the atmospheric backlight to the new wave. Keep its painted
    # intensity and vertex alpha, and leave both foreground mesh streams intact.
    glow,=[i for i in nif.indices("BSTriShape") if nif.name(i).startswith("DarkAndLightGlow")
           and nif.name(i).endswith(":0")]
    tint_vertices(nif.blocks[glow],design.halo,.68)
    if design.core_tint:
        core,=[i for i in nif.indices("BSTriShape") if nif.name(i).startswith("Wisps") and nif.name(i).endswith(":0")]
        tint_vertices(nif.blocks[core],*design.core_tint)
        if design.core_opacity is not None:
            core_id,=unpack("I",nif.blocks[core],92)
            core_shader=Shader.read(nif.blocks[core_id])
            core_shader.parameters[8]=design.core_opacity
            nif.blocks[core_id]=bytearray(core_shader.bytes())
    glow_id,=unpack("I",nif.blocks[glow],92)
    glow_shader=Shader.read(nif.blocks[glow_id])
    glow_shader.parameters[9]=design.halo_power
    nif.blocks[glow_id]=bytearray(glow_shader.bytes())

    # Keep the original UV distances and interpolation. Both the clock and the
    # last key must end at the new period for a seamless native loop.
    controller,=unpack("i",wave.prefix,8)
    tracks={6:design.drift[0],8:design.drift[1]}
    while controller!=-1:
        block=nif.blocks[controller]
        if nif.types[nif.kinds[controller]]!="BSEffectShaderPropertyFloatController":
            raise ValueError("Unexpected wave controller")
        interpolator,variable=unpack("II",block,26)
        period=tracks.pop(variable)
        data_ref,=unpack("I",nif.blocks[interpolator],4)
        data=nif.blocks[data_ref]
        if unpack("II",data)!=(2,1) or unpack("f",data,8)!=(0.0,):
            raise ValueError("Expected a two-key linear UV track")
        struct.pack_into("<f",block,18,period)
        struct.pack_into("<f",data,16,period)
        controller,=unpack("i",block)
    if tracks:
        raise ValueError("A native UV track was missing")

    if design.particle_gradient:
        particle=Shader.read(nif.blocks[particle_index])
        if design.atlas:
            name,columns,rows,_=design.atlas
            particle.source=texture(name)
            prefix=bytearray(particle.prefix)
            struct.pack_into("<I",prefix,12,unpack("I",prefix,12)[0] | 0x10)
            particle.prefix=bytes(prefix)
            # SSE particle sheets store an explicit rectangle for every sprite.
            data=nif.blocks[nif.one("NiPSysData")]
            old_frames,=unpack("I",data,47)
            rects=[packed("4f",x/columns,1/columns,y/rows,1/rows) for y in range(rows) for x in range(columns)]
            data[47:51+16*old_frames]=packed("I",len(rects))+b"".join(rects)
        elif not particle.gradient:
            raise ValueError("Expected an existing particle palette")
        particle.gradient=texture(design.particle_gradient)
        nif.blocks[particle_index]=bytearray(particle.bytes())
    emission=nif.blocks[nif.one("NiPSysEmitterCtlr")]
    rate_ref,=unpack("I",emission,26)
    if nif.types[nif.kinds[rate_ref]]!="NiFloatInterpolator" or unpack("i",nif.blocks[rate_ref],4)!=(-1,):
        raise ValueError("Expected a constant native particle birth rate")
    struct.pack_into("<f",nif.blocks[rate_ref],0,design.rate)
    emitter=nif.blocks[nif.one("NiPSysCylinderEmitter")]
    speed,spread=unpack("2f",emitter,13)
    struct.pack_into("<2f",emitter,13,speed*design.speed,spread*design.speed)
    if design.atlas:
        radius,variation=unpack("2f",emitter,53)
        struct.pack_into("<2f",emitter,53,radius*design.atlas[3],variation*design.atlas[3])
    colors=nif.blocks[nif.one("BSPSysSimpleColorModifier")]
    if len(colors)!=85:
        raise ValueError("Unexpected particle color modifier")
    for k,rgb in enumerate(design.particle_colors):
        struct.pack_into("<3f",colors,37+k*16,*(v/255 for v in bytes.fromhex(rgb)))
    if design.layer:
        front,=[i for i in nif.indices("BSTriShape") if nif.name(i).startswith("Wisps") and nif.name(i).endswith(":1")]
        add_wave_layer(nif,design,front)
    return nif.bytes()


