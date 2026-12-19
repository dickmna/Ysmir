using Mutagen.Bethesda;
using Mutagen.Bethesda.Archives;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;
using System.Text.Json;
using System.Security.Cryptography;

static class Release20
{
    const string Name = "Ysmir - Shout System Overhaul.esp";
    const SkyrimRelease SE = SkyrimRelease.SkyrimSE;
    static readonly ModKey Self = ModKey.FromFileName(Name);
    static FormKey DB(uint id) => new(ModKey.FromFileName("Dragonborn.esm"), id);
    static TranslatedString En(string text) => new(Language.English,text);
    static void Bind(ScriptEntry s, string n, FormKey key) {
        var p = new ScriptObjectProperty {Name="YSMR_"+n,Flags=ScriptProperty.Flag.Edited};
        p.Object.SetTo(key);
        s.Properties.Add(p);
    }

    // 1.7.1 contains both the playable encounters and three private bases kept for old saves.
    // The vision still inherits stats from Sovngarde. Update its fallback values as well.
    static void SetHero(Npc actor, bool felldir = false)
    {
        actor.Configuration.Level = new NpcLevel { Level = 100 };
        actor.Configuration.CalcMinLevel = actor.Configuration.CalcMaxLevel = 100;
        if (!felldir) return;
        var skyrim = ModKey.FromFileName("Skyrim.esm");
        // Lightning Storm, Blizzard, Fire Storm, Dragonhide. Retain the order of every other power.
        foreach (var id in new uint[] { 0x7E8E5, 0x7E8E4, 0x7A82B, 0xCDB70 }) {
            var spell = actor.ActorEffect!.Single(link => link.FormKey == new FormKey(skyrim, id));
            actor.ActorEffect!.Remove(spell);
        }
    }

    static void UpdateHeroes(SkyrimMod mod, bool patch)
    {
        var skyrim = ModKey.FromFileName("Skyrim.esm");
        foreach (var id in new uint[] { 0x44236, 0x44237, 0x44238 })
            SetHero(mod.Npcs[new FormKey(skyrim, id)], id == 0x44237);
        if (patch) return;
        foreach (var id in new uint[] { 0x923F9, 0x923FA, 0x923FB, 0xCDA00, 0xCD9F7, 0xCDA01 })
            SetHero(mod.Npcs[new FormKey(skyrim, id)], id is 0x923F9 or 0xCDA00);
        foreach (var npc in mod.Npcs.Where(n => n.FormKey.ModKey == Self &&
                     (n.EditorID!.StartsWith("YSMR_Valor_", StringComparison.Ordinal) ||
                      n.EditorID == "YSMR_Aspect_dlc2DBAncientDragonborn")))
            SetHero(npc);
    }

    public static void Build(string root)
    {
        string game = Environment.GetEnvironmentVariable("YSMIR_GAME_DATA")!;
        string obj = Path.Combine(root,"builder","obj");
        string strings = Path.Combine(root,"inputs","strings");
        Directory.CreateDirectory(strings);
        var bsa = Archive.CreateReader(GameRelease.SkyrimSE,Path.Combine(game,"Skyrim - Interface.bsa"));
        if (bsa.TryGetFolder("strings",out var files))
            foreach (var f in files.Files.Where(f=>f.Path.Contains("_english.",StringComparison.OrdinalIgnoreCase)))
                File.WriteAllBytes(Path.Combine(strings,Path.GetFileName(f.Path)),f.GetBytes());
        var read=new BinaryReadParameters{StringsParam=new StringsReadParameters {StringsFolderOverride=strings, BsaFolderOverride=strings, TargetLanguage=Language.English}};
        using var db=SkyrimMod.CreateFromBinaryOverlay(Path.Combine(game,"Dragonborn.esm"),SE,read);
        using var donor=SkyrimMod.CreateFromBinaryOverlay(Path.Combine(obj,"180",Name),SE);
        var manifest=JsonSerializer.Deserialize<Dictionary<string,uint>>(File.ReadAllText(Path.Combine(root,"inputs","stable-formids.json")))!;
        FormKey Own(string n)=>new(Self,manifest["YSMR_"+n]);
        var masters = new[]{"Skyrim","Update","Dawnguard","HearthFires","Dragonborn"}.Select(n=>ModKey.FromFileName(n+".esm")).ToArray();
        var stock = new Dictionary<FormKey,IShoutGetter>();
        var valid = new HashSet<FormKey>();
        foreach(var m in masters) {
            using var esm=SkyrimMod.CreateFromBinaryOverlay(Path.Combine(game,m.FileName.String),SE,read);
            foreach (var r in esm.EnumerateMajorRecords()) valid.Add(r.FormKey);
            foreach (var shout in esm.Shouts) stock[shout.FormKey]=shout.DeepCopy();
        }
        valid.Add(new FormKey(masters[0],0x14));
        var world = db.Worldspaces[DB(0x1C0B2)].DeepCopy();
        world.SubCells.Clear();
        world.LargeReferences.Clear(); // No large reference edits in this plugin.
        world.OffsetData=null; // Master-file offsets do not apply to a plugin.
        world.TopCell!.Persistent.Clear();
        world.TopCell.Temporary.Clear();
        if (world.TopCell.FormKey != DB(0x1C263)) throw new InvalidDataException("Unexpected Apocrypha parent");
        var placements=db.Worldspaces[world.FormKey].TopCell!.Persistent.OfType<IPlacedObjectGetter>().ToDictionary(o=>o.FormKey);
        var parent=placements[DB(0x39D98)];
        if (parent.Base.FormKey!=DB(0x39D86) || (parent.MajorRecordFlagsRaw&0x800)==0)
            throw new InvalidDataException("Expected the last disabled reward constellation");
        var center=parent.Placement!.Position;
        const float radius=400;
        float heading=299.4f*MathF.PI/180;
        var placed=new PlacedObject(Own("DragonbornConstellationRef"),SE) {
            EditorID="YSMR_DragonbornConstellationRef", MajorRecordFlagsRaw=0x400,
            EnableParent=new EnableParent(),
            Placement=new Placement {
                Position=new(center.X+radius*MathF.Sin(heading),center.Y+radius*MathF.Cos(heading),center.Z+65.785f),
                Rotation=new(0,0,heading)
            }
        };
        placed.EnableParent.Reference.SetTo(parent.FormKey);
        placed.Base.SetTo(Own("DragonbornConstellation"));
        world.TopCell.Persistent.Add(placed);
        var tree = new Mutagen.Bethesda.Skyrim.Activator(Own("DragonbornConstellation"),SE) {
            EditorID="YSMR_DragonbornConstellation", Name=En("Dragonborn"), ActivateTextOverride=En("Exchange Dragon Souls"),
            Model=new Model{File=@"ysmir\summit\dragonborn.nif"},
            ObjectBounds=new ObjectBounds {First=new(-115,-115,-115),Second=new(115,115,115)},
            VirtualMachineAdapter=new VirtualMachineAdapter()
        };
        tree.LoopingSound.SetTo(db.Activators[DB(0x39D81)].LoopingSound.FormKey);
        var script=new ScriptEntry{Name="DLC2MiraakAltarActivator"};
        Bind(script,"Pages",Own("SoulExchangePages"));
        Bind(script,"Summit",DB(0x179D7));
        Bind(script,"Reward",DB(0x29A26));
        Bind(script,"Combat",DB(0x1FF36));
        Bind(script,"NoSouls",DB(0x1FE96));
        tree.VirtualMachineAdapter.Scripts.Add(script);
        var write=new BinaryWriteParameters{MastersListContent=MastersListContentOption.NoCheck,MastersListOrdering=new MastersListOrderingByLoadOrder(masters)};
        // Forward the same edits to the three winning USSEP overrides without touching their bindings.
        const string ussepName="Ysmir - USSEP Patch.esp";
        var ussep=SkyrimMod.CreateFromBinary(Path.Combine(obj,"171",ussepName),SE);
        UpdateHeroes(ussep,patch:true);
        ussep.WriteToBinary(Path.Combine(root,"package","USSEP",ussepName),new BinaryWriteParameters{
            MastersListContent=MastersListContentOption.NoCheck,
            MastersListOrdering=new MastersListOrderingByLoadOrder(ussep.ModHeader.MasterReferences.Select(x=>x.Master).ToArray())});
        // The optional illusion patch wins SHOU 07097F. Its recovery must follow the installer.
        const string patch="Ysmir - Immersive Illusion Spells Patch.esp";
        var illusion=SkyrimMod.CreateFromBinary(Path.Combine(root,"package","Illusion",patch),SE);
        var voice=illusion.Shouts.Single();
        for(int i=0;i<3;i++) voice.WordsOfPower[i].RecoveryTime=stock[voice.FormKey].WordsOfPower[i].RecoveryTime;
        var patchOrder=illusion.ModHeader.MasterReferences.Select(x=>x.Master).ToArray();
        illusion.WriteToBinary(Path.Combine(obj,patch),new BinaryWriteParameters{
            MastersListContent=MastersListContentOption.NoCheck, MastersListOrdering=new MastersListOrderingByLoadOrder(patchOrder)});
        for(int mask=0;mask<16;mask++) {
            bool cd=(mask&1)!=0, scale=(mask&2)!=0, heal=(mask&4)!=0, trade=(mask&8)!=0;
            var mod=SkyrimMod.CreateFromBinary(Path.Combine(obj,"171",Name),SE);
            UpdateHeroes(mod,patch:false);
            mod.ModHeader.Description="Ysmir - Shout System Overhaul 2.0.0. Native shouts and selectable dragon soul features.";
            void Option(string key,bool enabled) {
                var g=new GlobalShort(Own(key),SE){ EditorID="YSMR_"+key, Data=(short)(enabled?1:0), MajorRecordFlagsRaw=0x40 };
                mod.Globals.Add(g);
            }
            Option("FiveSecondCooldown",cd);
            Option("SoulScaling",scale);
            Option("SoulHealing",heal);
            if(!cd) foreach(var shout in mod.Shouts) {
                var orig=stock[shout.FormKey];
                for(int i=0;i<3;i++) shout.WordsOfPower[i].RecoveryTime=orig.WordsOfPower[i].RecoveryTime;
                shout.MajorFlags=orig.MajorFlags;
            }
            var perk=mod.Perks[Own("DragonSoulPower")];
            if(!scale) {
                perk.Effects.Clear();
                mod.Remove(new[]{DB(0x17F7D),DB(0x1FB98)});
                var summon=mod.Spells[Own("Aspect_dlc2DBConjureAncientsCastBodySpell")];
                while(summon.Effects.Count>1) summon.Effects.RemoveAt(1);
            }
            if(!scale || !heal) perk.Description=En(scale ? "Each held dragon soul increases the power of your Voice by 2.5%." :
                heal ? "Absorbing a soul from a slain dragon fully restores your Health, Magicka and Stamina." : "");
            if(trade) {
                var pages=donor.FormLists[Own("SoulExchangePages")].DeepCopy();
                mod.FormLists.Add(pages);
                foreach(var k in pages.Items) mod.Messages.Add(donor.Messages[k.FormKey].DeepCopy());
                mod.Activators.Add(tree.DeepCopy());
                mod.Worldspaces.Add(world.DeepCopy());
            }
            mod.ModHeader.Stats.NextFormID=manifest.Values.Max()+1;
            var folder=Path.Combine(obj,"variants",mask.ToString("X1"));
            Directory.CreateDirectory(folder);
            var path=Path.Combine(folder,Name);
            mod.WriteToBinary(path,write);
            using var check=SkyrimMod.CreateFromBinaryOverlay(path,SE);
            var records=check.EnumerateMajorRecords().ToDictionary(r=>r.FormKey);
            foreach(var r in records.Values) {
                if(r.FormKey.ModKey==Self && manifest[r.EditorID!]!=r.FormKey.ID) throw new InvalidDataException(r.EditorID);
                foreach(var link in r.EnumerateFormLinks())
                    if(!link.FormKey.IsNull && !valid.Contains(link.FormKey) && !records.ContainsKey(link.FormKey))
                        throw new InvalidDataException($"{r.FormKey} => {link.FormKey}");
            }
            if(mask==15) File.Copy(path,Path.Combine(root,"package",Name),true);
            Console.WriteLine($"Variant {mask:X1}: {records.Count} records, all links resolved");
        }
    }
}
