using System.Buffers.Binary;
using System.Text;
using Mutagen.Bethesda.Skyrim;

sealed partial class YsmirBuild
{
    Dictionary<string,byte[]> ReadShoutModelFix() {
        var source=Environment.GetEnvironmentVariable("YSMIR_SHOUT_MODEL_FIX") ?? Path.Combine(root,"inputs","shout-model-fix");
        var meshes=new Dictionary<string,byte[]>();
        foreach(var (id,model) in new[]{(0x10EA48u,"MAGINVShoutSelfWhite"),(0x10EA47u,"MAGINVShoutPinkMagic"),(0x10F0FCu,"MAGINVShoutFrost")}) {
            var display=mod.Statics[K("Skyrim",id)].Model!;
            var filename=model+".nif";
            if(!display.File.GivenPath.Replace('\\','/').Equals("Magic/"+filename,StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Unexpected shared inventory model: "+display.File);
            var path="ysmir/inventory/"+filename.ToLowerInvariant();
            display.File=path;
            meshes.Add("meshes/"+path,File.ReadAllBytes(Path.Combine(source,"meshes","Magic",filename)));
        }
        return meshes;
    }

    // Read the size table and follow the named wisp's shader link in a Skyrim SE NIF.
    static (int Offset,int Length,int SizeField) FrontWave(byte[] mesh,string shapeName) {
        using var stream=new MemoryStream(mesh,false);
        using var reader=new BinaryReader(stream,Encoding.ASCII);
        string Text() => Encoding.ASCII.GetString(reader.ReadBytes(reader.ReadInt32()));
        stream.Position=Array.IndexOf(mesh,(byte)'\n')+1;
        if(reader.ReadUInt32()!=0x14020007 || reader.ReadByte()!=1 || reader.ReadUInt32()!=12)
            throw new InvalidDataException("Expected SSE inventory mesh");
        var blocks=reader.ReadInt32();
        if(reader.ReadUInt32()!=100)throw new InvalidDataException("Unexpected SSE stream version");
        for(int i=0;i<3;i++)reader.ReadBytes(reader.ReadByte());
        var types=Enumerable.Range(0,reader.ReadUInt16()).Select(_=>Text()).ToArray();
        var kinds=Enumerable.Range(0,blocks).Select(_=>types[reader.ReadUInt16()]).ToArray();
        var sizeTable=checked((int)stream.Position);
        var sizes=Enumerable.Range(0,blocks).Select(_=>reader.ReadInt32()).ToArray();
        var strings=reader.ReadInt32();
        reader.ReadInt32(); // Maximum string length.
        var names=Enumerable.Range(0,strings).Select(_=>Text()).ToArray();
        if(reader.ReadInt32()!=0)throw new InvalidDataException("Unexpected NIF block groups");
        var offsets=new int[blocks];
        for(int i=0;i<blocks;i++){
            offsets[i]=checked((int)stream.Position);
            stream.Seek(sizes[i],SeekOrigin.Current);
        }
        int At(int offset) => BinaryPrimitives.ReadInt32LittleEndian(mesh.AsSpan(offset,4));
        var shape=Enumerable.Range(0,blocks).Single(i=>kinds[i]=="BSTriShape" && names[At(offsets[i])]==shapeName);
        if(At(offsets[shape]+4)!=0)throw new InvalidDataException("Unexpected extra data on "+shapeName);
        var shader=At(offsets[shape]+92);
        if(kinds[shader]!="BSEffectShaderProperty" || At(offsets[shader]+4)!=0)
            throw new InvalidDataException("Expected effect shader on "+shapeName);
        return (offsets[shader],sizes[shader],sizeTable+4*shader);
    }

    static byte[] FixThrowVoice(byte[] white,byte[] throwVoice) {
        var fixedWave=FrontWave(white,"Wisps05:1");
        var custom=FrontWave(throwVoice,"Wisps08:1");
        // The shader's first 12 bytes link to the corrected graph. The remaining
        // material fields carry Throw Voice's original stripe texture and 5× UV tiling.
        var result=new byte[white.Length-fixedWave.Length+custom.Length];
        white.AsSpan(0,fixedWave.Offset+12).CopyTo(result);
        throwVoice.AsSpan(custom.Offset+12,custom.Length-12).CopyTo(result.AsSpan(fixedWave.Offset+12));
        white.AsSpan(fixedWave.Offset+fixedWave.Length).CopyTo(result.AsSpan(fixedWave.Offset+custom.Length));
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(fixedWave.SizeField),custom.Length);
        return result;
    }
}
