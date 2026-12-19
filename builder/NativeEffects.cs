using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;

sealed partial class YsmirBuild
{
    void BreathWall(string element, uint shoutID, uint hazardID, params uint[] traceSets) {
        var prefix = $"YSMR_{element}BreathWall";
        var wall = (Hazard)Copy(Orig<IHazardGetter>("Skyrim", hazardID), NewKey());
        wall.EditorID = prefix + "Hazard";
        var contact = (Spell)Copy(official[wall.Spell.FormKey], NewKey());
        contact.EditorID = prefix + "Spell";
        wall.Spell.SetTo(contact.FormKey);

        // Both stock contact spells start with elemental damage. Frost also carries a slow.
        var first = contact.Effects[0];
        var damage = (MagicEffect)Copy(official[first.BaseEffect.FormKey], NewKey());
        damage.EditorID = prefix + "Damage";
        damage.Keywords ??= new();
        damage.Keywords.Add(new FormLink<IKeywordGetter>(K("Skyrim", 0x46B99))); // MagicShout
        first.BaseEffect.SetTo(damage.FormKey);
        magnitudeExtras.Add(contact.FormKey);
        fixedDuration.Add(contact.FormKey);

        var privateImpacts = new Dictionary<FormKey, FormKey>();
        var traceKeys = traceSets.Select(id => K("Skyrim", id)).ToHashSet();
        // Dragonborn Frost's optional freeze also refers to the frost breath impact set.
        var effects = Words("Skyrim", shoutID).SelectMany(spell => spell.Effects)
            .Select(entry => entry.BaseEffect.FormKey).Distinct()
            .Select(key => (IMagicEffectGetter)official[key])
            .Where(effect => traceKeys.Contains(effect.ImpactData.FormKey));
        foreach (var group in effects.GroupBy(effect => effect.ImpactData.FormKey)) {
            var set = (ImpactDataSet)Copy(official[group.Key], NewKey());
            set.EditorID = $"{prefix}_{set.EditorID}";
            foreach (var material in set.Impacts) {
                var key = material.Impact.FormKey;
                var original = (IImpactGetter)official[key];
                if (original.Hazard.IsNull) continue;
                if (!privateImpacts.TryGetValue(key, out var replacement)) {
                    var impact = (Impact)Copy(original, NewKey());
                    impact.EditorID = $"{prefix}_{original.EditorID}";
                    impact.Hazard.SetTo(wall.FormKey);
                    replacement = impact.FormKey;
                    privateImpacts.Add(key, replacement);
                }
                material.Impact.SetTo(replacement);
            }
            foreach (var effect in group) EditEffect(effect.FormKey).ImpactData.SetTo(set.FormKey);
        }
    }

    void BattleFuryScaling() {
        // Keep the released 1.4.10 records and VMAD properties for outstanding effects.
        // FuryAttackSpeed gives new casts their own rank-specific delivery.
        var receiver=EditEffect(K("Dragonborn",0x3CECD));
        var script=receiver.VirtualMachineAdapter!.Scripts.Single(s=>s.Name.Equals("DLC2VoiceBattleFuryScript",StringComparison.OrdinalIgnoreCase));
        var normal=script.Properties.OfType<ScriptObjectProperty>().Single(p=>p.Name=="DLC2VoiceElementalFury").Object.FormKey;
        var delivery=(Spell)Copy(official[normal],NewKey());
        delivery.EditorID="YSMR_BattleFurySoulBuff";
        delivery.TargetType=TargetType.TargetActor;
        var original=delivery.Effects.Single();
        var buff=(MagicEffect)Copy(official[original.BaseEffect.FormKey],NewKey());
        buff.EditorID="YSMR_BattleFurySoulEnchantment";
        buff.TargetType=TargetType.TargetActor;
        original.BaseEffect.SetTo(buff.FormKey);
        script.Name="YSMR_BattleFury";
        Prop(script,"PlayerRef",K("Skyrim",0x14));
        Prop(script,"SoulScaledBuff",delivery.FormKey);
        magnitudeExtras.Add(delivery.FormKey);
    }

    void AuraWhisper() {
        FormKey[] native = [K("Skyrim",0x10319E), K("Skyrim",0x8AFCB)];
        var detection = new FormKey[2,2];
        // Rows preserve the original exterior/interior test on the magic effect.
        // Columns preserve FT's non-hostile/hostile shader and spell-item condition.
        for(int region=0;region<2;region++) {
            var location=((IMagicEffectGetter)official[native[region]]).Conditions;
            for(int color=0;color<2;color++) {
                var key=region==color ? native[region] : NewKey();
                var effect=(MagicEffect)Copy(ft.MagicEffects[native[color]],key);
                effect.RemapLinks(remap);
                if(region!=color)
                    effect.EditorID=region==0 ? "YSMR_AuraWhisperExteriorEnemy" : "YSMR_AuraWhisperInteriorFriend";
                effect.Conditions.AddRange(location.Select(c=>c.DeepCopy()));
                detection[region,color]=key;
            }
        }
        foreach(var voice in Words("Skyrim",0x7097B)) {
            var regions=voice.Effects.Take(2).ToArray();
            var colors=ft.Spells[voice.FormKey].Effects;
            voice.Effects.RemoveAt(1);
            voice.Effects.RemoveAt(0);
            for(int region=0;region<2;region++) {
                for(int color=0;color<2;color++) {
                    var entry=regions[region].DeepCopy();
                    entry.BaseEffect.SetTo(detection[region,color]);
                    entry.Conditions.AddRange(colors[color].Conditions.Select(c=>c.DeepCopy()));
                    voice.Effects.Insert(2*region+color,entry);
                }
            }
        }
    }

    void Dismay() {
        var playerCaster=Is(K("Skyrim",7));
        playerCaster.RunOnType=Condition.RunOnType.Target;
        var hostileToPlayer=new IsHostileToActorConditionData();
        hostileToPlayer.TargetNpc.Link.SetTo(K("Skyrim",0x14));
        foreach(var id in new uint[]{0x23959,0x2395C,0x2395D}) {
            var fear=EditEffect(K("Skyrim",id));
            var original=fear.Conditions.ToArray();
            fear.Conditions.Clear();
            foreach(var rule in original) {
                fear.Conditions.Add(rule);
                if(rule.Data is not (HasKeywordConditionData or IsUndeadConditionData))continue;
                // (native rule OR player caster) AND (native rule OR hostile to player).
                // An excluded species must satisfy both exceptions. Each hit applies fear once.
                rule.Flags |= Condition.Flag.OR;
                fear.Conditions.Add(Cond(playerCaster.DeepCopy()));
                fear.Conditions.Add(rule.DeepCopy());
                fear.Conditions.Add(Cond(hostileToPlayer.DeepCopy()));
            }
        }
    }

    void NativeTargets() {
        AuraWhisper();
        Dismay();
        // Paralysis is native. This script only changes the frozen actor's magic resistance and armor.
        foreach (var key in new[] { K("Skyrim", 0xA0366), K("Dragonborn", 0x20E96) }) {
            var scripts = EditEffect(key).VirtualMachineAdapter!.Scripts;
            scripts.Remove(scripts.Single(s => s.Name.Equals("VoiceIceFormScript", StringComparison.OrdinalIgnoreCase)));
        }
        foreach(var id in new uint[]{0x82A37,0x82A36,0x82A38}) {
            var effect=EditEffect(K("Skyrim",id));
            foreach(var species in effect.Conditions.Where(c=>c.Data is HasKeywordConditionData or IsUndeadConditionData).ToArray())
                effect.Conditions.Remove(species);
        }
        mod.Shouts[K("Skyrim",0x7097E)].Description=Txt("The Voice soothes those around you, easing their desire to fight or flee.");
        var weakness=M(K(FT,0x800));
        // Skyrim plays Marked for Death's release on the health effect.
        mod.MagicEffects[weakness].Sounds?.RemoveAll(slot => slot.Type == MagicEffect.SoundType.Release);
        int rank=0;
        foreach(var voice in Words("Skyrim",0x7097C))
            voice.Effects.Add(Eff(weakness,25,0,(uint)(10*++rank)));

        var push=EditEffect(K("Skyrim",0x7F82F));
        var script=push.VirtualMachineAdapter!.Scripts.Single(s=>s.Name.Equals("VoicePushEffectScript",StringComparison.OrdinalIgnoreCase));
        script.Name="YSMR_VoicePush";
    }

    static readonly (uint Summon, uint Memory)[] valorHeroes = [
        (0x923F9, 0xCDA00), (0x923FA, 0xCD9F7), (0x923FB, 0xCDA01)
    ];

    static void ValorLevel(Npc hero) {
        hero.Configuration.Level = new NpcLevel { Level = 150 };
        hero.Configuration.CalcMinLevel = 150;
        hero.Configuration.CalcMaxLevel = 150;
    }

    void ValorPerks(Npc hero, FormKey original) {
        hero.Perks ??= new();
        foreach (var perk in ft.Npcs[original].Perks!)
            if (!hero.Perks.Any(p => p.Perk.FormKey == perk.Perk.FormKey))
                hero.Perks.Add(perk.DeepCopy());
    }

    void ValorEquipment(Npc hero) {
        // Take just the outfit and carried items from this appearance of the hero.
        // In particular, Felldir has no inventory entries in FT.
        var source = ft.Npcs[hero.FormKey];
        hero.DefaultOutfit.SetTo(source.DefaultOutfit.FormKey);
        hero.Items = null;
        if (source.Items is { Count: > 0 } items) {
            hero.Items = new();
            foreach (var item in items)
                hero.Items.Add(item.DeepCopy());
        }
    }

    void ValorHero(Npc hero, uint summonID, bool vision = false) {
        // All three appearances use the summon as their combat reference. Keep
        // the story actors' own flags, packages, aliases and template relationships.
        var source = ft.Npcs[K("Skyrim", summonID)];
        if (hero.FormKey == source.FormKey) {
            hero.Configuration.TemplateFlags &= ~(NpcConfiguration.TemplateFlag.Stats |
                                                   NpcConfiguration.TemplateFlag.Inventory);
            if (!source.CombatStyle.IsNull)
                hero.Configuration.TemplateFlags &= ~NpcConfiguration.TemplateFlag.AIData;
        }
        // The vision inherits level and stats from the matching Sovngarde hero.
        if (!vision) ValorLevel(hero);
        hero.Class.SetTo(source.Class.FormKey);
        var skills = hero.PlayerSkills!;
        foreach (var (skill, value) in source.PlayerSkills!.SkillValues)
            skills.SkillValues[skill] = value;
        foreach (var (skill, value) in source.PlayerSkills.SkillOffsets)
            skills.SkillOffsets[skill] = value;
        if (!source.CombatStyle.IsNull)
            hero.CombatStyle.SetTo(source.CombatStyle.FormKey);

        ValorEquipment(hero);
        ValorPerks(hero, source.FormKey);
        var powers = hero.ActorEffect!;
        powers.Clear();
        var glow = K("Skyrim", 0x10B2DE);
        foreach (var effect in source.ActorEffect!) {
            var key = effect.FormKey;
            // The heroes are still alive when the Elder Scroll shows the past.
            if (vision && key == glow) continue;
            // MQ206 waits for Gormlaith's OnDying event. Omit Healing only in the vision.
            if (hero.FormKey == K("Skyrim", 0xCD9F7) && key == K("Skyrim", 0x12FCC)) continue;
            // Hakon has no recorded Whirlwind Sprint or Elemental Fury lines.
            if (summonID == 0x923FB) {
                if (key == K("Skyrim", 0x2F7BA)) key = K("Skyrim", 0x3F9EA);
                if (key == K("Skyrim", 0x32921)) key = K("Skyrim", 0x2395A);
            }
            powers.Add(new FormLink<ISpellRecordGetter>(key));
        }
        if (powers.Count(s => s.FormKey == glow) != (vision ? 0 : 1))
            throw new InvalidDataException("Unexpected Sovngarde glow for " + hero.EditorID);
    }

    void CallOfValor() {
        foreach (var (summonID, memoryID) in valorHeroes) {
            var summon = Orig<INpcGetter>("Skyrim", summonID);
            var memory = Orig<INpcGetter>("Skyrim", memoryID);
            var original = (INpcGetter)official[summon.Template.FormKey];
            if (memory.Template.FormKey != original.FormKey)
                throw new InvalidDataException("Hero variants must share the same Skyrim base: " + summon.EditorID);

            // Keep the released private base available to references already in saves.
            var legacy = (Npc)Copy(original, NewKey());
            legacy.EditorID = "YSMR_Valor_" + original.EditorID;
            ValorLevel(legacy);

            ValorHero((Npc)Copy(original, original.FormKey), summonID);
            ValorHero((Npc)Copy(summon, summon.FormKey), summonID);
            ValorHero((Npc)Copy(memory, memory.FormKey), summonID, vision: true);
        }
    }

    string? WriteUssepHeroPatch() {
        const string ussepName = "Unofficial Skyrim Special Edition Patch.esp";
        var directory = Path.Combine(root, "package", "USSEP");
        var patchKey = ModKey.FromFileName("Ysmir - USSEP Patch.esp");
        var path = Path.Combine(directory, patchKey.FileName.String);
        var formerMain = Path.Combine(directory, output.FileName.String);
        if (File.Exists(formerMain)) File.Delete(formerMain);
        var source = Environment.GetEnvironmentVariable("YSMIR_USSEP_PLUGIN")
            ?? Path.Combine(game, ussepName);
        if (!File.Exists(source)) {
            if (File.Exists(path)) File.Delete(path);
            return null;
        }
        var ussep = Load(source, localized: true);
        var patch = new SkyrimMod(patchKey, SkyrimRelease.SkyrimSE);
        patch.ModHeader.Author = mod.ModHeader.Author;
        patch.ModHeader.Description = "Preserves USSEP's pickpocket protection on the three Sovngarde heroes with Ysmir's levels and perks.";
        patch.ModHeader.Flags |= SkyrimModHeader.HeaderFlag.Small;
        // All three overrides belong to Skyrim. Both mods are explicit masters so
        // the patch wins after Ysmir and its script is supplied by USSEP.
        var masters = new[] { K("Skyrim",0).ModKey, ModKey.FromFileName(ussepName), output };
        foreach (var master in masters)
            patch.ModHeader.MasterReferences.Add(new MasterReference { Master = master });
        foreach (var (summonID, _) in valorHeroes) {
            var key = Orig<INpcGetter>("Skyrim", summonID).Template.FormKey;
            var hero = patch.Npcs.DuplicateInAsNewRecord(ussep.Npcs[key], key);
            ValorHero(hero, summonID);
            if (hero.EnumerateFormLinks().Any(l => !l.FormKey.IsNull && !masters.Contains(l.FormKey.ModKey)))
                throw new InvalidDataException("USSEP hero requires a new master: " + hero.EditorID);
        }
        Directory.CreateDirectory(directory);
        patch.WriteToBinary(path, new BinaryWriteParameters {
            MastersListContent = MastersListContentOption.NoCheck,
            MastersListOrdering = new MastersListOrderingByLoadOrder(masters)
        });
        return Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(path)));
    }

    void DrainVitality() {
        // The same Dawnguard FormIDs are observed by BCE and used by the six dragon spells.
        foreach (uint id in new uint[] {0x844A, 0x8448, 0x8449}) {
            var key = K("Dawnguard", id);
            var effect = EditEffect(key);
            effect.Archetype = new MagicEffectArchetype {
                Type = MagicEffectArchetype.TypeEnum.Absorb, ActorValue = effect.Archetype.ActorValue
            };
            effect.Description = ft.MagicEffects[key].Description?.DeepCopy();
            // Preserve the released forms for active effects and third-party references.
            var legacy = (MagicEffect)Copy(effect, NewKey());
            legacy.EditorID = "YSMR_Absorb_" + effect.EditorID;
            legacy.MenuDisplayObject.SetTo(M(ft.MagicEffects[key].MenuDisplayObject.FormKey));
        }
    }

    void DragonAspect() {
        var armsKey=K("Dragonborn",0x1DF8F);
        var arms=(Perk)Copy(official[armsKey],armsKey);
        var schools=ft.Perks[armsKey].Effects.OfType<IPerkEntryPointModifyValueGetter>()
            .Single(p=>p.EntryPoint==APerkEntryPointEffect.EntryType.ModSpellMagnitude).DeepCopy();
        schools.Conditions.Insert(0,Tab(0,Cond(Is(K("Skyrim",7)))));
        arms.Effects.Add(schools);

        // The shared body effect grants fire resistance first and equal frost resistance second.
        var elementalResistKey=K("Dragonborn",0x1DF98);
        EditEffect(elementalResistKey).SecondActorValueWeight=1;
        var resist=(MagicEffect)Copy(ft.MagicEffects[elementalResistKey],NewKey());
        resist.EditorID="YSMR_DragonAspectMagicResistance";
        resist.Keywords?.RemoveAll(k=>k.FormKey.ModKey==ft.ModKey);
        resist.RemapLinks(remap);
        // These official records also drive Miraak's attack. Keep the player summon private.
        var helpers=new Dictionary<FormKey,FormKey>();
        foreach(var id in new uint[]{0x31853,0x31854,0x31855,0x31856,0x265AA})
            helpers[K("Dragonborn",id)]=NewKey();
        foreach(var (source,key) in helpers) {
            var record=Copy(source.ID==0x265AA?official[source]:sources[source],key);
            record.EditorID="YSMR_Aspect_"+official[source].EditorID;
            record.RemapLinks(helpers);
            record.RemapLinks(remap);
            if(record is Npc ancient) {
                ancient.Configuration.Level=new NpcLevel{Level=100};
                ancient.Configuration.CalcMinLevel=100;ancient.Configuration.CalcMaxLevel=100;
            } else if(record is MagicEffect e && source.ID==0x31854) {
                e.VirtualMachineAdapter!.Scripts.Single().Name="YSMR_AncientDragonborn";
            } else if(record is Spell s && source.ID==0x31855) {
                s.Effects.Single().Data!.Duration=20;
                magnitudeExtras.Add(s.FormKey);
            }
        }
        var headKey=K("Dragonborn",0x1DF9B);
        var head=(Perk)Copy(official[headKey],headKey);
        var support=ft.Perks[headKey].Effects.OfType<IPerkAbilityEffectGetter>().Single().DeepCopy();
        support.RemapLinks(helpers);
        head.Effects.Add(support);
        var ability=mod.Spells[helpers[K("Dragonborn",0x31853)]];
        // Keep the hit listener active for the whole third word, including combat gaps.
        var conditions=ability.Effects.Single().Conditions;
        conditions.Remove(conditions.Single(c=>c.Data is IsInCombatConditionData));
        conditions.Add(Cond(Is(K("Skyrim",7))));

        foreach(var voice in Words("Dragonborn",0x1DF92).Skip(1)) {
            var entry=voice.Effects[0];
            var vanilla=EditEffect(entry.BaseEffect.FormKey);
            var personal=(MagicEffect)Copy(vanilla,NewKey());
            personal.EditorID="YSMR_Aspect_"+vanilla.EditorID;
            personal.MenuDisplayObject.SetTo(M(ft.MagicEffects[vanilla.FormKey].MenuDisplayObject.FormKey));
            var scripts=personal.VirtualMachineAdapter!.Scripts;
            scripts.Remove(scripts.Single(sc=>sc.Name.Equals("dlc2DBSummonAncientSCRIPT",StringComparison.OrdinalIgnoreCase)));
            entry.BaseEffect.SetTo(personal.FormKey);
            voice.Effects.Add(Eff(resist.FormKey,25,0,300));
        }
        DragonAspectRecovery();
        mod.Shouts[K("Dragonborn",0x1DF92)].Description=Txt("Take on the mighty aspect of a dragon, delivering colossal blows, with an armored hide and more powerful shouts.");
        foreach(var voice in Words("Dragonborn",0x1DF92)) {
            var e=EditEffect(voice.Effects[0].BaseEffect.FormKey);
            e.Description=Txt("Power attacks deal 25% more damage, armor increases by <mag>, and Destruction and Restoration spells are 25% stronger for <dur> seconds.");
        }
    }
}
