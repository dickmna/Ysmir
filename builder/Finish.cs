using Mutagen.Bethesda;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using System.Text.Json;
using System.Security.Cryptography;
using Mutagen.Bethesda.Archives;

sealed partial class YsmirBuild
{
    static string ResourcePath(string path) => System.Text.RegularExpressions.Regex.Replace(path,"forceful tongue",@"ysmir\resources",System.Text.RegularExpressions.RegexOptions.IgnoreCase);
    void AssetsAndModels() {
        // Forward FT display models even where another reference replaced the
        // functional effect (notably the direct-actor-value Elemental Fury).
        foreach(var e in mod.MagicEffects)if(ft.MagicEffects.TryGetValue(e.FormKey,out var original)&&!original.MenuDisplayObject.IsNull)
            e.MenuDisplayObject.SetTo(M(original.MenuDisplayObject.FormKey));
        foreach(var voice in Words("Skyrim",0x5196A)) {
            var effect=EditEffect(voice.Effects[0].BaseEffect.FormKey);
            effect.HitEffectArt.SetTo(M(ft.MagicEffects[effect.FormKey].HitEffectArt.FormKey));
        }
        EditEffect(K("Dawnguard",0x1AA33)).MenuDisplayObject.SetTo(
            EditEffect(K("Dawnguard",0x15714)).MenuDisplayObject.FormKey);
        var elementalModel=M(ft.MagicEffects[K("Skyrim",0x2C56F)].MenuDisplayObject.FormKey);
        foreach(var e in mod.MagicEffects.Where(e=>e.EditorID?.StartsWith("YSMR_Elemental_VoiceElementalFury")==true))e.MenuDisplayObject.SetTo(elementalModel);
        var ftPath=Environment.GetEnvironmentVariable("YSMIR_FT_PLUGIN")??Path.Combine(root,"inputs","ft",FT);
        var archivePath=Path.ChangeExtension(ftPath,".bsa");
        var archive=Archive.CreateReader(GameRelease.SkyrimSE,archivePath);
        var correctedModels=ReadShoutModelFix();
        // Remove the retired private Fire Breath mesh from incremental builds.
        var retiredFireMesh=Path.Combine(root,"package","meshes","ysmir","inventory","fire.nif");
        if(File.Exists(retiredFireMesh))File.Delete(retiredFireMesh);
        var privateModels=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase){
            ["meshes/dlc02/effects/maginvshoutbendwill.nif"]="meshes/ysmir/inventory/bendwill.nif"
        };
        foreach(var stat in mod.Statics)if(stat.Model is {} model) {
            var path=model.File.ToString().Replace('\\','/');
            if(!path.StartsWith("meshes/",StringComparison.OrdinalIgnoreCase))path="meshes/"+path;
            if(privateModels.TryGetValue(path,out var replacement))model.File=replacement[7..];
            else if(path.Contains("forceful tongue",StringComparison.OrdinalIgnoreCase))model.File=ResourcePath(model.File.GivenPath);
        }
        foreach(var art in mod.ArtObjects)if(art.Model is {} model) {
            if(model.File.GivenPath.Contains("forceful tongue",StringComparison.OrdinalIgnoreCase))model.File=ResourcePath(model.File.GivenPath);
        }
        var assets=new List<object>();
        void WriteAsset(string path,byte[] data) {
            var target=Path.Combine(root,"package",path);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            File.WriteAllBytes(target,data);
            assets.Add(new{path,bytes=data.Length,sha256=Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant()});
        }
        foreach(var file in archive.Files) {
            var path=file.Path.Replace('\\','/');
            if(!(path.StartsWith("meshes/",StringComparison.OrdinalIgnoreCase)||path.StartsWith("textures/",StringComparison.OrdinalIgnoreCase)))continue;
            if(path.Equals("meshes/magic/maginvshoutfire.nif",StringComparison.OrdinalIgnoreCase))continue;
            if(path.Contains("phantom",StringComparison.OrdinalIgnoreCase)||path.Equals("meshes/dungeons/nordic/chambers/powerwordsah.nif",StringComparison.OrdinalIgnoreCase))continue;
            if(privateModels.TryGetValue(path,out var replacement))path=replacement;
            path=ResourcePath(path).Replace('\\','/');
            var data=file.GetBytes();
            if(path.EndsWith(".nif",StringComparison.OrdinalIgnoreCase)) {
                // Equal-length ASCII path substitution preserves all NIF block
                // sizes, string lengths, geometry, materials and animations.
                var renamed=System.Text.Encoding.Latin1.GetBytes(ResourcePath(System.Text.Encoding.Latin1.GetString(data)));
                if(renamed.Length!=data.Length)throw new InvalidDataException("NIF path substitution changed its size");
                data=renamed;
            }
            if(path.Equals("meshes/ysmir/resources/maginvshoutthrowvoice.nif",StringComparison.OrdinalIgnoreCase))
                data=FixThrowVoice(correctedModels["meshes/ysmir/inventory/maginvshoutselfwhite.nif"],data);
            WriteAsset(path,data);
        }
        foreach(var (path,data) in correctedModels)WriteAsset(path,data);
        WriteAsset("meshes/"+StormBeamModel.Replace('\\','/'),File.ReadAllBytes(Path.Combine(root,"builder","obj","storm-call-arc.nif")));
        var furyDir = Path.Combine(root, "builder", "obj", "fury-art");
        var furyFiles = JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(Path.Combine(furyDir, "files.json")))!;
        foreach (var (path, digest) in furyFiles) {
            var data = File.ReadAllBytes(Path.Combine(furyDir, path));
            if (!Convert.ToHexString(SHA256.HashData(data)).Equals(digest, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Fury asset changed: " + path);
            WriteAsset(path, data);
        }
        File.Delete(Path.Combine(root,"package","meshes","ysmir","storm","strikeimpact.nif"));
        File.WriteAllText(Path.Combine(root,"reports","assets.json"),JsonSerializer.Serialize(assets,new JsonSerializerOptions{WriteIndented=true}));
    }
    void OwnNamespace() {
        foreach(var r in mod.EnumerateMajorRecords())
            if(r.EditorID?.StartsWith("FT_",StringComparison.Ordinal)==true)r.EditorID="YSMR_"+r.EditorID[3..];
        foreach(var e in mod.MagicEffects)foreach(var s in e.VirtualMachineAdapter?.Scripts??[])
            foreach(var p in s.Properties)if(p.Name=="FT_DLC2VoiceDragonAspectSummon")p.Name="YSMR_DragonAspectSummon";
        var ids=mod.EnumerateMajorRecords().Select(r=>r.EditorID).Where(id=>id!=null).ToArray();
        if(ids.Distinct(StringComparer.OrdinalIgnoreCase).Count()!=ids.Length)throw new InvalidDataException("Duplicate EditorID after namespace migration");
    }
    void PreserveFormIDs() {
        // The released IDs are a build input, not a consequence of iteration
        // order. Reserve removed IDs too; new records only append to this map.
        var manifest=JsonSerializer.Deserialize<Dictionary<string,uint>>(File.ReadAllText(Path.Combine(root,"inputs","stable-formids.json")))!;
        var records=mod.EnumerateMajorRecords().Where(r=>r.FormKey.ModKey==output).ToArray();
        var next=manifest.Values.Max()+1;
        var keys=new Dictionary<FormKey,FormKey>();
        foreach(var r in records.OrderBy(r=>r.EditorID,StringComparer.Ordinal)) {
            if(string.IsNullOrEmpty(r.EditorID))throw new InvalidDataException("New record lacks EditorID");
            if(!manifest.TryGetValue(r.EditorID,out var id))manifest[r.EditorID]=id=next++;
            keys[r.FormKey]=new FormKey(output,id);
        }
        if(manifest.Values.Distinct().Count()!=manifest.Count||manifest.Values.Any(id=>id<0x800||id>0xFFF))throw new InvalidDataException("Invalid stable FormID manifest");
        mod.Remove(records.Select(r=>r.FormKey).ToArray());
        foreach(var r in records)Copy(r,keys[r.FormKey]);
        foreach(var r in mod.EnumerateMajorRecords())r.RemapLinks(keys);
        foreach(var key in remap.Keys.ToArray())remap[key]=keys.GetValueOrDefault(remap[key],remap[key]);
        File.WriteAllText(Path.Combine(root,"reports","stable-formids.json"),JsonSerializer.Serialize(manifest,new JsonSerializerOptions{WriteIndented=true}));
    }
    public void Run() {
        Inputs();
        Foundation();
        NativeTargets();
        CallOfValor();
        Elemental();
        Sprint();
        SoulTear();
        DrainVitality();
        DragonAspect();
        SlowTime();
        Storm();
        BattleFuryScaling();
        BreathWall("Fire", 0x3F9EA, 0x8F3EE, 0x26113, 0x647BD);
        BreathWall("Frost", 0x5D16B, 0x8F3F4, 0x49B64);
        Progression();
        AssetsAndModels();
        ShoutAudio();
        FuryAttackSpeed();
        // These six original forms supply all of their own game data and presentation.
        // References to them resolve through the load order, including the USSEP school fix.
        mod.Remove(new uint[]{0x3EA30,0x44255,0xA44C0,0xEA075,0xFEAD2,0x46B85}.Select(id=>K("Skyrim",id)).ToArray());
        OwnNamespace();
        List("YSMR_NPCShoutReplacements",[]);
        PreserveFormIDs();
        PlayerCooldown();
        var all=mod.EnumerateMajorRecords().ToDictionary(r=>r.FormKey);
        var errors=all.Values.SelectMany(r=>r.EnumerateFormLinks().Where(l=>!l.FormKey.IsNull&&l.FormKey!=K("Skyrim",0x14)&&!all.ContainsKey(l.FormKey)&&!official.ContainsKey(l.FormKey)).Select(l=>$"{r.EditorID} {r.FormKey} -> {l.FormKey}")).Distinct().ToArray();
        File.WriteAllLines(Path.Combine(root,"reports","unresolved.txt"),errors);
        if(errors.Length>0)throw new InvalidDataException("Unresolved links: "+string.Join("; ",errors.Take(15)));
        mod.ModHeader.Author="dickmna";
        mod.ModHeader.Description="Ysmir - Shout System Overhaul 1.4.19. Original shout mechanics with selected enhancements and Ysmir audio. Dragon souls grant 2.5% shout growth. Player shouts use 5-second base recovery with native modifiers. Nord heroes level 150. Requires only official masters.";
        mod.ModHeader.Flags|=SkyrimModHeader.HeaderFlag.Small;
        var path=Path.Combine(root,"package",output.FileName.String);
        var masters=new[]{"Skyrim","Update","Dawnguard","Dragonborn"}.Select(n=>K(n,0).ModKey).ToArray();
        mod.ModHeader.MasterReferences.Clear();foreach(var master in masters)mod.ModHeader.MasterReferences.Add(new MasterReference{Master=master});
        Console.WriteLine("Writing plugin");
        var write = new BinaryWriteParameters{MastersListContent=MastersListContentOption.NoCheck,MastersListOrdering=new MastersListOrderingByLoadOrder(masters)};
        mod.WriteToBinary(path,write);
        using var check=SkyrimMod.CreateFromBinaryOverlay(path,SkyrimRelease.SkyrimSE);
        var masterCount=check.ModHeader.MasterReferences.Count;
        var questKey=M(K(FT,0xF89));
        Directory.CreateDirectory(Path.Combine(root,"package","SEQ"));
        // SEQ is an array of file-relative uint32 FormIDs, with no count/header.
        using(var w=new BinaryWriter(File.Create(Path.Combine(root,"package","SEQ",Path.GetFileNameWithoutExtension(output.FileName.String)+".seq"))))w.Write(((uint)masterCount<<24)|questKey.ID);
        // The engine starts the SEQ quest, and the player alias looks up the optional
        // NPC replacement list by ID. Other private records are reached through ESP links.
        var roots = all.Keys.Where(key => key.ModKey != output).Append(questKey)
            .Append(Named("YSMR_NPCShoutReplacements").FormKey);
        var reachable = new HashSet<FormKey>();
        var pending = new Stack<FormKey>(roots);
        while (pending.TryPop(out var current)) {
            if (!reachable.Add(current)) continue;
            foreach (var link in all[current].EnumerateFormLinks()) {
                if (all.ContainsKey(link.FormKey)) pending.Push(link.FormKey);
            }
        }
        var unreferenced = all.Values.Where(r => r.FormKey.ModKey == output && !reachable.Contains(r.FormKey))
            .Select(r => r.EditorID).Order(StringComparer.Ordinal).ToArray();
        var report=new {
            output=Path.GetFileName(path),inputs=inputHashes,sha256=Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path))),ussepPatchSHA256=WriteUssepHeroPatch(),bytes=new FileInfo(path).Length,
            masters=check.ModHeader.MasterReferences.Select(m=>m.Master.ToString()).ToArray(),records=all.Count,newRecords=all.Count(p=>p.Key.ModKey==output),
            shouts=check.Shouts.Select(s=>new {id=s.FormKey.ToString(),s.EditorID,flags=s.MajorFlags.ToString(),words=s.WordsOfPower.Select(w=>new{spell=w.Spell.FormKey.ToString(),w.RecoveryTime}).ToArray()}).ToArray(),
            spells=check.Spells.Select(s=>new{id=s.FormKey.ToString(),s.EditorID,effects=s.Effects.Select(e=>new{id=e.BaseEffect.FormKey.ToString(),e.Data?.Magnitude,e.Data?.Area,e.Data?.Duration}).ToArray()}).ToArray(),
            effects=check.MagicEffects.Select(e=>new{id=e.FormKey.ToString(),e.EditorID,type=e.Archetype.Type.ToString(),flags=e.Flags.ToString(),projectile=e.Projectile.FormKey.ToString(),keywords=e.Keywords?.Select(k=>k.FormKey.ToString()).ToArray(),scripts=e.VirtualMachineAdapter?.Scripts.Select(s=>s.Name).ToArray(),links=e.EnumerateFormLinks().Where(l=>!l.FormKey.IsNull).Select(l=>l.FormKey.ToString()).ToArray(),properties=e.VirtualMachineAdapter?.Scripts.SelectMany(s=>s.Properties.OfType<IScriptObjectPropertyGetter>().Select(p=>new{script=s.Name,p.Name,id=p.Object.FormKey.ToString()})).ToArray()}).ToArray(),
            baseline=check.Spells.Where(s=>official.ContainsKey(s.FormKey)).Select(s=>(ISpellGetter)official[s.FormKey]).Select(s=>new{id=s.FormKey.ToString(),s.EditorID,effects=s.Effects.Select(e=>new{id=e.BaseEffect.FormKey.ToString(),name=official[e.BaseEffect.FormKey].EditorID,e.Data?.Magnitude,e.Data?.Area,e.Data?.Duration}).ToArray()}).ToArray(),
            unreferencedPrivateRecords=unreferenced,unresolved=errors
        };
        File.WriteAllText(Path.Combine(root,"reports","build.json"),JsonSerializer.Serialize(report,new JsonSerializerOptions{WriteIndented=true}));
        Console.WriteLine($"Wrote {path}: {all.Count} records, {check.Shouts.Count} shouts, {new FileInfo(path).Length} bytes.");
    }
}
