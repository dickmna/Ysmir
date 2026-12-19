using Mutagen.Bethesda;
using Mutagen.Bethesda.Archives;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Strings;
using System.Text.Json;
using System.Security.Cryptography;

if (args.Length == 2 && args[1] == "--v2") { Release20.Build(args[0]); return; }
using var build = new YsmirBuild(args.Length>0?Path.GetFullPath(args[0]):Path.GetFullPath(".."));
build.Run();

sealed partial class YsmirBuild : IDisposable
{
    readonly string root;
    readonly string game = Environment.GetEnvironmentVariable("YSMIR_GAME_DATA") ?? throw new InvalidOperationException("Set YSMIR_GAME_DATA to the original Skyrim Special Edition Data folder.");
    readonly List<ISkyrimModDisposableGetter> loaded = new();
    readonly Dictionary<FormKey, IMajorRecordGetter> official = new(), sources = new();
    readonly Dictionary<FormKey, FormKey> remap = new();
    readonly List<object> inputHashes = new();
    readonly ModKey output = ModKey.FromFileName("Ysmir - Shout System Overhaul.esp");
    readonly SkyrimMod mod;
    ISkyrimModDisposableGetter ft = null!, elemental = null!, sprint = null!, soulTear = null!;
    uint nextID = 0x800;
    static readonly string FT = "ForcefulTongue.esp", EF = "Elemental Fury for MCO ADXP.esp", WS = "WhirlwindSprintRedone version 2.esp";
    static FormKey K(string master, uint id) => new(ModKey.FromFileName(master.Contains('.') ? master : master + ".esm"), id);
    FormKey NewKey() => new(output, nextID++);
    FormKey M(FormKey key) => remap.GetValueOrDefault(key, key);
    static TranslatedString Txt(string s) => new(Language.English, s);
    IMajorRecord Named(string id) => mod.EnumerateMajorRecords().Single(r => r.EditorID == id);
    T Orig<T>(string master, uint id) where T : IMajorRecordGetter => (T)official[K(master,id)];
    static bool Phantom(IMajorRecordGetter r) => (r.EditorID ?? "").Contains("Phantom", StringComparison.OrdinalIgnoreCase) || (r.EditorID ?? "").Contains("WordWallBroken");
    static readonly (string,uint)[] PlayerShouts = {
        ("Skyrim",0x13E07),("Skyrim",0x2395A),("Skyrim",0x2F7BA),("Skyrim",0x32920),("Skyrim",0x32921),
        ("Skyrim",0x3CD34),("Skyrim",0x3F9EA),("Skyrim",0x44250),("Skyrim",0x46B8C),("Skyrim",0x48AC9),
        ("Skyrim",0x5196A),("Skyrim",0x5D16B),("Skyrim",0x5FC77),("Skyrim",0x7097B),("Skyrim",0x7097C),
        ("Skyrim",0x7097D),("Skyrim",0x7097E),("Skyrim",0x7097F),("Skyrim",0x70980),("Skyrim",0x70981),
        ("Dawnguard",0x30D2),("Dawnguard",0x7CB6),("Dawnguard",0x8A62),
        ("Dragonborn",0x179D8),("Dragonborn",0x1DF92),("Dragonborn",0x200C0),("Dragonborn",0x2AD09)
    };
    public YsmirBuild(string root) { this.root=root; mod=new SkyrimMod(output,SkyrimRelease.SkyrimSE); Directory.CreateDirectory(Path.Combine(root,"reports"));Directory.CreateDirectory(Path.Combine(root,"package")); }
    ISkyrimModDisposableGetter Load(string path, bool localized=false) {
        if(Path.GetExtension(path).Equals(".esp",StringComparison.OrdinalIgnoreCase))inputHashes.Add(new{name=Path.GetFileName(path),sha256=Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path)))});
        var read=localized?new BinaryReadParameters{StringsParam=new StringsReadParameters { StringsFolderOverride=Path.Combine(root,"inputs","strings"), BsaFolderOverride=Path.Combine(root,"inputs","strings"),TargetLanguage=Language.English }}:new BinaryReadParameters();
        var m=SkyrimMod.CreateFromBinaryOverlay(path,SkyrimRelease.SkyrimSE,read); loaded.Add(m); return m;
    }
    void Inputs() {
        var strings=Path.Combine(root,"inputs","strings"); Directory.CreateDirectory(strings);
        foreach(var archiveName in new[]{"Skyrim - Interface.bsa","Update.bsa","Dawnguard.bsa","HearthFires.bsa","Dragonborn.bsa"}) {
            var path=Path.Combine(game,archiveName); if(!File.Exists(path))continue;
            var archive=Archive.CreateReader(GameRelease.SkyrimSE,path);
            if(archive.TryGetFolder("strings",out var folder)) foreach(var file in folder.Files.Where(f=>f.Path.Contains("_english.",StringComparison.OrdinalIgnoreCase)))
                File.WriteAllBytes(Path.Combine(strings,Path.GetFileName(file.Path)),file.GetBytes());
        }
        foreach(var name in new[]{"Skyrim","Update","Dawnguard","HearthFires","Dragonborn"})
            foreach(var r in Load(Path.Combine(game,name+".esm"),true).EnumerateMajorRecords())official[r.FormKey]=r;
        // Compile the player alias against the real Dawnguard quest interface.
        var importFolder=Path.Combine(root,"inputs","quest-interface");
        Directory.CreateDirectory(importFolder);
        var misc=Archive.CreateReader(GameRelease.SkyrimSE,Path.Combine(game,"Skyrim - Misc.bsa"));
        foreach (var file in new[] { "dlc1vqdragonscript.pex", "visualeffect.pex" }) {
            var stock = misc.Files.Single(f => f.Path.Replace('\\','/').Equals("scripts/" + file, StringComparison.OrdinalIgnoreCase));
            File.WriteAllBytes(Path.Combine(importFolder, file), stock.GetBytes());
        }
        ft=Load(Environment.GetEnvironmentVariable("YSMIR_FT_PLUGIN") ?? Path.Combine(root,"inputs","ft",FT));
        elemental=Load(Environment.GetEnvironmentVariable("YSMIR_ELEMENTAL_PLUGIN") ?? Path.Combine(root,"inputs","elemental","Main Files","No Shaders",EF));
        sprint=Load(Environment.GetEnvironmentVariable("YSMIR_SPRINT_PLUGIN") ?? Path.Combine(root,"inputs","sprint","data",WS));
        soulTear=Load(Environment.GetEnvironmentVariable("YSMIR_SOUL_TEAR_PLUGIN") ?? Path.Combine(root,"inputs","Soul Tear Area Of Effect Vanilla Damage.esp"));
        foreach(var m in new[]{ft,elemental,sprint}) foreach(var r in m.EnumerateMajorRecords())sources[r.FormKey]=r;
        Console.WriteLine($"Loaded {official.Count} official records; FT {ft.EnumerateMajorRecords().Count()} records");
    }
    IMajorRecord Copy(IMajorRecordGetter r, FormKey key) {
        mod.Remove(new[]{key});
        return r switch {
            IShoutGetter x => mod.Shouts.DuplicateInAsNewRecord(x,key),
            ISpellGetter x => mod.Spells.DuplicateInAsNewRecord(x,key),
            IMagicEffectGetter x => mod.MagicEffects.DuplicateInAsNewRecord(x,key),
            IProjectileGetter x => mod.Projectiles.DuplicateInAsNewRecord(x,key),
            IPerkGetter x => mod.Perks.DuplicateInAsNewRecord(x,key),
            INpcGetter x => mod.Npcs.DuplicateInAsNewRecord(x,key),
            IRaceGetter x => mod.Races.DuplicateInAsNewRecord(x,key),
            IObjectEffectGetter x => mod.ObjectEffects.DuplicateInAsNewRecord(x,key),
            IStaticGetter x => mod.Statics.DuplicateInAsNewRecord(x,key),
            IEffectShaderGetter x => mod.EffectShaders.DuplicateInAsNewRecord(x,key),
            IVisualEffectGetter x => mod.VisualEffects.DuplicateInAsNewRecord(x,key),
            IArtObjectGetter x => mod.ArtObjects.DuplicateInAsNewRecord(x,key),
            IExplosionGetter x => mod.Explosions.DuplicateInAsNewRecord(x,key),
            IHazardGetter x => mod.Hazards.DuplicateInAsNewRecord(x,key),
            IImpactGetter x => mod.Impacts.DuplicateInAsNewRecord(x,key),
            IImpactDataSetGetter x => mod.ImpactDataSets.DuplicateInAsNewRecord(x,key),
            IGlobalGetter x => mod.Globals.DuplicateInAsNewRecord(x,key),
            IFormListGetter x => mod.FormLists.DuplicateInAsNewRecord(x,key),
            IKeywordGetter x => mod.Keywords.DuplicateInAsNewRecord(x,key),
            IQuestGetter x => mod.Quests.DuplicateInAsNewRecord(x,key),
            IMessageGetter x => mod.Messages.DuplicateInAsNewRecord(x,key),
            ISoundDescriptorGetter x => mod.SoundDescriptors.DuplicateInAsNewRecord(x,key),
            _ => throw new InvalidOperationException("Unsupported record "+r.GetType()+" "+r.EditorID)
        };
    }
    MagicEffect EditEffect(FormKey key) => mod.MagicEffects.TryGetValue(key,out var effect)
        ? effect : (MagicEffect)Copy(official[key],key);
    Spell EditSpell(FormKey key) => mod.Spells.TryGetValue(key,out var spell)
        ? spell : (Spell)Copy(official[key],key);
    IEnumerable<Spell> Words(string master,uint id) =>
        mod.Shouts[K(master,id)].WordsOfPower.Select(w=>EditSpell(w.Spell.FormKey));

    void Foundation() {
        // Only the controller, a named extra effect and the presentation resources come from FT.
        var controller=new uint[]{0xF86,0xF87,0xF88,0xF89,0x800,0x817}.Select(id=>K(FT,id));
        var art=ft.EnumerateMajorRecords().Where(r=>(r is IStaticGetter or IArtObjectGetter) &&
            !Phantom(r) && (r.EditorID??"").Contains("MAGINV",StringComparison.OrdinalIgnoreCase));
        var resources=controller.Select(k=>sources[k]).Concat(art)
            .Where(r=>r.FormKey!=Orig<IShoutGetter>("Skyrim",0x3F9EA).MenuDisplayObject.FormKey).ToArray();
        foreach(var r in resources.Where(r=>r.FormKey.ModKey==ft.ModKey))remap[r.FormKey]=NewKey();
        foreach(var r in resources)Copy(r,M(r.FormKey)).RemapLinks(remap);
        foreach(var (master,id) in PlayerShouts) {
            var key=K(master,id);
            var shout=(Shout)Copy(official[key],key);
            var appearance=ft.Shouts[key];
            if(!appearance.MenuDisplayObject.IsNull)shout.MenuDisplayObject.SetTo(M(appearance.MenuDisplayObject.FormKey));
            shout.MajorFlags &= ~Shout.MajorFlag.TreatSpellsAsPowers;
            foreach(var word in shout.WordsOfPower) {
                word.RecoveryTime=5;
                var voice=EditSpell(word.Spell.FormKey);
                if(ft.Spells.TryGetValue(voice.FormKey,out var visual) && !visual.MenuDisplayObject.IsNull)
                    voice.MenuDisplayObject.SetTo(M(visual.MenuDisplayObject.FormKey));
                foreach(var entry in voice.Effects) {
                    var k=entry.BaseEffect.FormKey;
                    // Only materialize an effect when Ysmir supplies a display model or sound.
                    if(ft.MagicEffects.TryGetValue(k,out var presentation) &&
                        (!presentation.MenuDisplayObject.IsNull || presentation.Sounds?.Count>0))
                        EditEffect(k);
                }
            }
        }
    }
    static Effect Eff(FormKey key,float magnitude=0,uint area=0,uint duration=0) {
        var e=new Effect{Data=new EffectData{Magnitude=magnitude,Area=(int)area,Duration=(int)duration}}; e.BaseEffect.SetTo(key);return e;
    }
    MagicEffect Effect(string name, MagicEffectArchetype.TypeEnum type,TargetType target=TargetType.Self) {
        var e=new MagicEffect(NewKey(),SkyrimRelease.SkyrimSE){EditorID=name,Name=Txt(name),Archetype=new MagicEffectArchetype{Type=type,ActorValue=ActorValue.None},CastType=CastType.FireAndForget,TargetType=target,Flags=MagicEffect.Flag.HideInUI|MagicEffect.Flag.NoArea,MagicSkill=ActorValue.None,ResistValue=ActorValue.None};mod.MagicEffects.Add(e);return e;
    }
    Spell Spell(string name, TargetType target=TargetType.Self) {
        var s=new Spell(NewKey(),SkyrimRelease.SkyrimSE){EditorID=name,Name=Txt(name),Type=SpellType.Spell,CastType=CastType.FireAndForget,TargetType=target,Flags=SpellDataFlag.NoAbsorbOrReflect};mod.Spells.Add(s);return s;
    }
    ScriptEntry Script(MagicEffect effect,string name) {
        effect.VirtualMachineAdapter??=new VirtualMachineAdapter();var s=new ScriptEntry{Name=name};effect.VirtualMachineAdapter.Scripts.Add(s);return s;
    }
    static void Prop(ScriptEntry s,string name,FormKey key) {var p=new ScriptObjectProperty{Name=name,Flags=ScriptProperty.Flag.Edited};p.Object.SetTo(key);s.Properties.Add(p);}
    public void Dispose(){foreach(var l in loaded)l.Dispose();}
}
