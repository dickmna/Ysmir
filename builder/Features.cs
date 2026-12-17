using Mutagen.Bethesda;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Records;

sealed partial class YsmirBuild
{
    void PlayerCooldown() {
        // Reuse the released player alias; native cast events need no polling
        // or registration, and no third-party shout records are referenced.
        var quest=(Quest)Named("YSMR_GeneralControllerQuest");
        var player=quest.Aliases.Single(a=>a.ForcedReference.FormKey==K("Skyrim",0x14));
        var alias=new QuestFragmentAlias{Property=new ScriptObjectProperty{Alias=checked((short)player.ID)}};
        alias.Property.Object.SetTo(quest.FormKey);
        alias.Scripts.Add(new ScriptEntry{Name="YSMR_ShoutCooldown"});
        quest.VirtualMachineAdapter??=new QuestAdapter{FileName=string.Empty};
        quest.VirtualMachineAdapter.Aliases.Add(alias);
    }
    readonly List<FormKey> magnitudeExtras=new();
    readonly List<FormKey> fixedMagnitude=new(), fixedDuration=new();
    void Elemental() {
        // Only the plugin's native spell/effect graph is used; no animation assets or DAC.
        var imported=new List<IMajorRecord>();
        foreach(var r in elemental.EnumerateMajorRecords()) {
            if(r is IShoutGetter)continue;
            var key=r.FormKey.ModKey==elemental.ModKey ? NewKey() : r.FormKey;
            if(key!=r.FormKey)remap[r.FormKey]=key;
            var c=Copy(r,key); if(key.ModKey==output)c.EditorID="YSMR_Elemental_"+r.EditorID; imported.Add(c);
        }
        foreach(var r in imported)r.RemapLinks(remap);
        // All three ranks share these effects. Frost drains Stamina equal to its
        // soul-scaled Health damage. Shock drains half its Health damage from Magicka.
        mod.MagicEffects[M(K(EF,0x813))].SecondActorValueWeight=1;
        mod.MagicEffects[M(K(EF,0x823))].SecondActorValueWeight=0.5f;
        // FuryAttackSpeed restores the original temporary enchantment after importing the legacy records.
        mod.Remove(new[]{K("Skyrim",0x2C593),K("Skyrim",0x2C594)});
        var active=new Keyword(NewKey(),SkyrimRelease.SkyrimSE){EditorID="YSMR_ElementalFuryActive"};mod.Keywords.Add(active);
        for(int tier=0;tier<3;tier++) {
            var key=K("Skyrim",new uint[]{0x2C595,0x9CD4E,0x9CD4F}[tier]);
            var carrier=mod.Spells[key].Effects[0].BaseEffect.FormKey;
            var display=mod.Spells[key].MenuDisplayObject.FormKey;
            var voice=(Spell)Copy(official[key],key);
            voice.MenuDisplayObject.SetTo(display);
            voice.Effects[0].BaseEffect.SetTo(carrier);
            var e=mod.MagicEffects[carrier];
            if(carrier==K("Skyrim",0x2C56F)) {
                // Haknir's combat buff also uses this original weapon-enchantment effect.
                e=(MagicEffect)Copy(e,NewKey());
                e.EditorID="YSMR_Elemental_VoiceElementalFury1";
                voice.Effects[0].BaseEffect.SetTo(e.FormKey);
                mod.Remove(new[]{carrier});
            }
            // Recasting any rank replaces the previous rank through native
            // keyword dispelling; no stacked speed bonuses or extra script.
            e.Keywords=new(){new FormLink<IKeywordGetter>(active.FormKey)};
            e.Flags|=MagicEffect.Flag.DispelWithKeywords|MagicEffect.Flag.PowerAffectsDuration;
            e.Description=Txt("Attack faster for <dur> seconds. Attacks may release bursts of fire, frost and shock.");
            // Restore the actual vanilla bonuses and duration from the original spell.
            voice.Effects[0].Data!.Magnitude=new[]{1.3f,1.5f,1.7f}[tier];voice.Effects[0].Data!.Duration=15;
            var script=Script(e,"YSMR_ElementalFury");
            foreach(var (name,id) in new[]{("Fire",0x850u),("Frost",0x860u),("Shock",0x870u)})Prop(script,name,M(K(EF,id+(uint)tier)));
            // Radius is structural, not damage: never amplify the 12-foot burst cloak.
            foreach(var (id,shader) in new[]{(0x800u,0x1B212u),(0x810u,0x1F03Au),(0x820u,0x57C67u)}) {
                var cloak=mod.MagicEffects[M(K(EF,id+(uint)tier))];
                cloak.Flags &= ~(MagicEffect.Flag.PowerAffectsMagnitude|MagicEffect.Flag.PowerAffectsDuration);
                // Reduced Shaders: original fire/frost/shock surface shaders,
                // identical at all ranks. No full-cloak art or extra script.
                cloak.HitShader.SetTo(K("Skyrim",shader));
            }
            foreach(var id in new[]{0x850u,0x860u,0x870u}) {
                fixedMagnitude.Add(M(K(EF,id+(uint)tier)));
                fixedDuration.Add(M(K(EF,id+(uint)tier)));
            }
            // Use the low, middle and high native Chaos Damage enchantments as the
            // damage scale. The three existing cloak/contact chains retain their art.
            var chaos=Orig<IObjectEffectGetter>("Dragonborn",new uint[]{0x2C46E,0x2C470,0x2C472}[tier]);
            var baseDamage=chaos.Effects.Select(slot=>slot.Data!.Magnitude).Distinct().Single();
            foreach(var id in new[]{0x853u,0x863u,0x873u}) {
                var contact=mod.Spells[M(K(EF,id+(uint)tier))];
                contact.Effects.Single().Data!.Magnitude=baseDamage;
                magnitudeExtras.Add(contact.FormKey);
                fixedDuration.Add(contact.FormKey);
            }
        }
    }
    void Sprint() {
        // Karstaag's cloak delivers a projectile-free push to each hostile actor.
        // Its boss-state and blocking conditions belong to that encounter.
        var nativePush=Orig<IMagicEffectGetter>("Dragonborn",0x29EC9);
        var push=Effect("YSMR_SprintStagger",nativePush.Archetype.Type,nativePush.TargetType);
        push.CastType=nativePush.CastType;
        push.Flags|=MagicEffect.Flag.Hostile|MagicEffect.Flag.NoMagnitude;
        push.Conditions.Add(nativePush.Conditions.Single(c=>c.Data is IIsHostileToActorConditionDataGetter).DeepCopy());
        push.VirtualMachineAdapter=Orig<IMagicEffectGetter>("Skyrim",0x10CAAD).VirtualMachineAdapter!.DeepCopy();

        // The concentration variant of Whirlwind Cloak has no random roll.
        var contact=(Spell)Copy(Orig<ISpellGetter>("Dragonborn",0x17734),NewKey());
        contact.EditorID="YSMR_SprintStaggerSpell";
        var hit=contact.Effects.Single();
        hit.BaseEffect.SetTo(push.FormKey);
        hit.Data!.Magnitude=0;

        var cloak=(MagicEffect)Copy(sprint.MagicEffects[K(WS,0x802)],NewKey());
        cloak.EditorID="YSMR_SprintCollision";
        ((MagicEffectCloakArchetype)cloak.Archetype).Association.SetTo(contact.FormKey);
        cloak.Flags &= ~(MagicEffect.Flag.PowerAffectsMagnitude|MagicEffect.Flag.PowerAffectsDuration);
        foreach(var voice in Words("Skyrim",0x2F7BA)) {
            fixedMagnitude.Add(voice.FormKey);
            fixedDuration.Add(voice.FormKey);
            voice.Effects.Add(Eff(cloak.FormKey,9,0,1));
        }
    }
    void SoulTear() {
        // Kotoy's 300-damage ESP is a build input. Remap every private link, including
        // the death listener's SpellRef and the reanimation effect's command-limit perk.
        var names=new Dictionary<uint,string>{
            [0xAA01]="YSMR_SoulTearPiercing", [0xFB02]="YSMR_SoulTearCommandLimit",
            [0xFB03]="YSMR_SoulTearReanimate", [0xFB04]="YSMR_SoulTearReanimateSpell"
        };
        var keys=names.Keys.ToDictionary(id=>new FormKey(soulTear.ModKey,id), id=>NewKey());
        foreach(var source in soulTear.EnumerateMajorRecords()) {
            var key=source.FormKey;
            bool local=keys.TryGetValue(key,out var newKey);
            var record=Copy(source,local?newKey:key);
            if(local)record.EditorID=names[key.ID];
            record.RemapLinks(keys);
            if(record is Projectile missile) {
                var vanilla=Orig<IProjectileGetter>("Dawnguard",0x7CBB);
                missile.Model=vanilla.Model!.DeepCopy();
                missile.MuzzleFlashDuration=vanilla.MuzzleFlashDuration;
                missile.FadeDuration=vanilla.FadeDuration;
            } else if(record is MagicEffect effect) {
                var vanilla=Orig<IMagicEffectGetter>("Dawnguard",local?0x7CB4:key.ID);
                effect.Name=vanilla.Name?.DeepCopy();
                effect.Description=vanilla.Description?.DeepCopy();
                effect.HitEffectArt.SetTo(vanilla.HitEffectArt.FormKey);
                effect.ImpactData.SetTo(vanilla.ImpactData.FormKey);
                effect.ImageSpaceModifier.SetTo(vanilla.ImageSpaceModifier.FormKey);
                if(!vanilla.MenuDisplayObject.IsNull)effect.MenuDisplayObject.SetTo(vanilla.MenuDisplayObject.FormKey);
                if(local) {
                    effect.Sounds=new();
                    foreach(var sound in vanilla.Sounds!)effect.Sounds.Add(sound.DeepCopy());
                }
            } else if(record is Spell spell) {
                var vanilla=Orig<ISpellGetter>("Dawnguard",local?0x7CBA:key.ID);
                spell.Name=vanilla.Name?.DeepCopy();
                spell.Description=vanilla.Description.DeepCopy();
                var menu=!local && ft.Spells.TryGetValue(key,out var visual) && !visual.MenuDisplayObject.IsNull
                    ? M(visual.MenuDisplayObject.FormKey) : vanilla.MenuDisplayObject.FormKey;
                spell.MenuDisplayObject.SetTo(menu);
            }
        }
        magnitudeExtras.Add(keys[new FormKey(soulTear.ModKey,0xFB04)]);
    }
    void DragonAspectRecovery() {
        // Isolate the head's 20% recovery modifier from the rank's scalable armor and damage.
        var spell=mod.Spells[K("Dragonborn",0x1DF99)];
        var entry=spell.Effects.Single(e=>e.BaseEffect.FormKey==K("Dragonborn",0x1DF9A));
        var recovery=Spell("YSMR_DragonAspectRecovery");
        recovery.Effects.Add(entry.DeepCopy());
        fixedMagnitude.Add(recovery.FormKey);
        magnitudeExtras.Add(recovery.FormKey);
        var relay=Effect("YSMR_DragonAspectRecoveryCast",MagicEffectArchetype.TypeEnum.Script);
        relay.Flags |= MagicEffect.Flag.NoMagnitude|MagicEffect.Flag.NoDuration;
        Prop(Script(relay,"magicCastAnotherSpellScript"),"CastSpellName",recovery.FormKey);
        spell.Effects[spell.Effects.IndexOf(entry)]=Eff(relay.FormKey);
    }
    void SlowTime() {
        var source=EditEffect(K("Skyrim",0x48ACD));
        var world=(MagicEffect)Copy(source,NewKey());
        world.EditorID="YSMR_SlowTimeWorld";
        world.Sounds?.Clear(); // A single release is already bound to each outer effect.
        var innerKeys=new List<FormKey>();
        var immunity=new Perk(NewKey(),SkyrimRelease.SkyrimSE){EditorID="YSMR_SlowTimePlayerClock",NumRanks=1};
        mod.Perks.Add(immunity);
        // Slow Time Edit grants the perk before the nested Voice cast. Skyrim queries this
        // entry point without a reliable magic-item argument, including on the first frame.
        immunity.Effects.Add(new PerkEntryPointModifyValue{
            EntryPoint=APerkEntryPointEffect.EntryType.ModPlayerMagicSlowdown,PerkConditionTabCount=2,
            Modification=PerkEntryPointModifyValue.ModificationType.Set,Value=1});
        int rank=0;
        foreach(var voice in Words("Skyrim",0x48AC9)) {
            var original=voice.Effects.Single();
            var inner=Spell("YSMR_SlowTimeWorldSpell"+(++rank));
            inner.Type=SpellType.Voice;
            inner.Flags=(SpellDataFlag)1; // Manual cost, as in Slow Time Edit.
            inner.Effects.Add(original.DeepCopy());
            inner.Effects[0].BaseEffect.SetTo(world.FormKey);
            innerKeys.Add(inner.FormKey);
            fixedMagnitude.Add(inner.FormKey);
            magnitudeExtras.Add(inner.FormKey);
            var relay=Effect("YSMR_SlowTimeCast"+rank,MagicEffectArchetype.TypeEnum.Script);
            relay.Name=source.Name?.DeepCopy();
            relay.Description=Txt("Slows the world for <dur> seconds while you move at normal speed.");
            relay.MenuDisplayObject.SetTo(M(ft.MagicEffects[source.FormKey].MenuDisplayObject.FormKey));
            relay.Flags=(MagicEffect.Flag)0x28C00; // Original reference flags, HasPerk evaluated at start.
            relay.PerkToApply.SetTo(immunity.FormKey);
            var alreadyActive=new HasPerkConditionData();alreadyActive.Perk.Link.SetTo(immunity.FormKey);
            relay.Conditions.Add(Cond(alreadyActive,0));
            var cast=Script(relay,"magicCastAnotherSpellScript");
            cast.Properties.Add(new ScriptBoolProperty{Name="AimAtTargets",Flags=ScriptProperty.Flag.Edited,Data=false});
            Prop(cast,"CastSpellName",inner.FormKey);
            voice.Effects[0]=Eff(relay.FormKey,0,0,(uint)original.Data!.Duration);
        }
        // Dragon Aspect explicitly enumerates the three outer voice spells. Give the world
        // effect the same duration so that its clock and the temporary player perk expire together.
        var head=mod.Perks[K("Dragonborn",0x1DF9B)];
        var tab=head.Effects.OfType<PerkEntryPointModifyValue>()
            .Where(p=>p.EntryPoint==APerkEntryPointEffect.EntryType.ModSpellDuration)
            .SelectMany(p=>p.Conditions).Single(t=>t.Conditions.Any(c=>c.Data is GetIsIDConditionData id &&
                id.Object.Link.FormKey==K("Skyrim",0x48AD0)));
        tab.Conditions.Last().Flags |= Condition.Flag.OR;
        for(int i=0;i<innerKeys.Count;i++)tab.Conditions.Add(Cond(Is(innerKeys[i]),or:i<innerKeys.Count-1));
    }
    static ConditionFloat Cond(ConditionData data,float compare=1,CompareOperator op=CompareOperator.EqualTo,bool or=false) =>
        new(){Data=data,ComparisonValue=compare,CompareOperator=op,Flags=or?Condition.Flag.OR:0};
    static GetIsIDConditionData Is(FormKey key) {var d=new GetIsIDConditionData();d.Object.Link.SetTo(key);return d;}
    static IsInListConditionData In(FormKey key) {var d=new IsInListConditionData();d.FormList.Link.SetTo(key);return d;}
    const string StormBeamModel = @"ysmir\storm\lightning.nif";

    void Storm() {
        foreach(var voice in Words("Skyrim",0x7097D))
            voice.Effects[0].Data!.Area=600;
        // The staff of Jyrik Gauldurson also uses the stock projectile.
        var beam=(Projectile)Copy(Orig<IProjectileGetter>("Skyrim",0xE4CB5),NewKey());
        beam.EditorID="YSMR_StormLightningProjectile";
        beam.Model!.File=StormBeamModel;
        var damage=(MagicEffect)Copy(Orig<IMagicEffectGetter>("Skyrim",0xE4CB6),NewKey());
        damage.EditorID="YSMR_Shout_ShockDamageBoltStormAimed";
        damage.Projectile.SetTo(beam.FormKey);
        damage.Keywords??=new();
        if(!damage.Keywords.Any(x=>x.FormKey==K("Skyrim",0x46B99)))
            damage.Keywords.Add(new FormLink<IKeywordGetter>(K("Skyrim",0x46B99)));
        foreach(var id in new uint[]{0xE4CB7,0xE98A2,0xE98A3}) {
            var spell=EditSpell(K("Skyrim",id));
            spell.Effects.Single().BaseEffect.SetTo(damage.FormKey);
            magnitudeExtras.Add(spell.FormKey);
        }
        // Only the random weather casts use the surface effect. Actor-targeted
        // bolts retain the 1.4.15 projectile, impact sound and damage.
        var flash = (Explosion)Copy(Orig<IExplosionGetter>("Skyrim",0xEAFE3),NewKey());
        flash.EditorID = "YSMR_StormSurfaceFlash";
        var shock = Orig<IExplosionGetter>("Skyrim",0x3BF7A);
        flash.Model = new Model { File = shock.Model!.File.GivenPath };
        flash.ObjectBounds = shock.ObjectBounds.DeepCopy();
        flash.Radius = shock.Radius;
        var surface = (Projectile)Copy(beam, NewKey());
        surface.EditorID = "YSMR_StormSurfaceBeam";
        surface.CollisionLayer.SetTo(K("Skyrim", 0x8878B)); // World geometry, no actors.
        // A zero-area spell needs its impact on the projectile itself.
        surface.Flags |= Projectile.Flag.Explosion;
        surface.Explosion.SetTo(flash.FormKey);
        var arc = (MagicEffect)Copy(damage, NewKey());
        arc.EditorID = "YSMR_StormSurfaceArc";
        arc.Projectile.SetTo(surface.FormKey);
        arc.Explosion.SetToNull();
        var ambient = (Spell)Copy(mod.Spells[K("Skyrim",0xE4CB7)], NewKey());
        ambient.EditorID = "YSMR_StormSurfaceBolt";
        ambient.Effects.Clear();
        ambient.Effects.Add(Eff(arc.FormKey));
        foreach (var voice in Words("Skyrim",0x7097D)) {
            var weather = EditEffect(voice.Effects[1].BaseEffect.FormKey);
            var controller = weather.VirtualMachineAdapter!.Scripts.Single(x =>
                x.Name.Equals("magicProjectileStormScript", StringComparison.OrdinalIgnoreCase));
            var cast = controller.Properties.OfType<ScriptObjectProperty>().Single(x => x.Name == "SpellRef");
            if (cast.Object.FormKey != K("Skyrim",0xE4CB7)) throw new InvalidDataException("Unexpected ambient spell");
            cast.Object.SetTo(ambient.FormKey);
        }
    }
    FormList List(string name,IEnumerable<FormKey> items) {
        var l=new FormList(NewKey(),SkyrimRelease.SkyrimSE){EditorID=name};foreach(var k in items)l.Items.Add(new FormLink<ISkyrimMajorRecordGetter>(k));mod.FormLists.Add(l);return l;
    }
    static PerkCondition Tab(byte tab,params Condition[] conditions) {var p=new PerkCondition{RunOnTabIndex=tab};p.Conditions.AddRange(conditions);return p;}
    void MiraakSoulPower() {
        var counter = K("Dragonborn", 0x200E0); // DLC2SoulStealCount, including the summit dragons.
        var ability = Spell("YSMR_MiraakDragonSouls");
        ability.Type = SpellType.Ability;
        ability.CastType = CastType.ConstantEffect;

        // The fixed three in Miraak's death reward are a recoverable bonus. His base
        // value mirrors the DLC's net count, so returned souls and old saves work too.
        var reserve = Effect("YSMR_MiraakSoulReserve", MagicEffectArchetype.TypeEnum.ValueModifier);
        reserve.Archetype.ActorValue = ActorValue.DragonSouls;
        reserve.CastType = CastType.ConstantEffect;
        reserve.Flags |= MagicEffect.Flag.Recover | MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoHitEvent;
        ability.Effects.Add(Eff(reserve.FormKey, 3));

        var sync = Effect("YSMR_MiraakSoulSync", MagicEffectArchetype.TypeEnum.Script);
        sync.CastType = CastType.ConstantEffect;
        sync.Flags |= MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoHitEvent;
        Prop(Script(sync, "YSMR_VoicePush"), "MiraakStolenSouls", counter);
        var mismatch = new ConditionGlobal {
            Data = new GetBaseActorValueConditionData { ActorValue = ActorValue.DragonSouls },
            CompareOperator = CompareOperator.NotEqualTo,
        };
        mismatch.ComparisonValue.SetTo(counter);
        var update = Eff(sync.FormKey);
        update.Conditions.Add(mismatch);
        ability.Effects.Add(update);

        var perk = (Perk)Named("YSMR_DragonSoulPower");
        // The projections inherit the template's spell list (which includes perks).
        // The summit boss has his own spell list and must receive both entries directly.
        foreach (var id in new uint[] { 0x17F7D, 0x1FB98 }) {
            var key = K("Dragonborn", id);
            var miraak = (Npc)Copy(official[key], key);
            miraak.Perks!.Add(new PerkPlacement { Perk = perk.ToLink(), Rank = 1 });
            miraak.ActorEffect!.Add(ability.ToLink<ISpellRecordGetter>());
        }
        var push = EditEffect(K("Skyrim", 0x7F82F)).VirtualMachineAdapter!.Scripts.Single(s => s.Name == "YSMR_VoicePush");
        Prop(push, "SoulPower", perk.FormKey);
    }

    const float DragonSoulRate = .025f;

    void Progression() {
        var perk=mod.Perks[M(K(FT,0xF86))];perk.EditorID="YSMR_DragonSoulPower";perk.Name=Txt("Dragon Soul Power");
        perk.Description=Txt("Each held dragon soul increases the power of your Voice by 2.5%. Absorbing a soul from a slain dragon fully restores your Health, Magicka and Stamina.");perk.Conditions.Clear();perk.Effects.Clear();
        var slowIDs=new uint[]{0x48AD0,0x48AD1,0x48AD2}.Select(x=>K("Skyrim",x)).ToArray();
        fixedMagnitude.AddRange(slowIDs);
        // These two combat Voice spells use untagged effects. The scripted soul command
        // does carry MagicShout, but its five-second scene cue must keep its stock timing.
        magnitudeExtras.Add(K("Dragonborn", 0x3D2AD)); // Miraak's third word of Cyclone
        magnitudeExtras.Add(K("Dragonborn", 0x3D5B2)); // Miraak's Dragon Aspect
        fixedMagnitude.Add(K("Dragonborn", 0x34813));
        fixedDuration.Add(K("Dragonborn", 0x34813));
        var magnitudeExceptions=List("YSMR_FixedMagnitudeSpells",fixedMagnitude.Distinct());
        var durationExceptions=List("YSMR_FixedDurationSpells",fixedDuration.Distinct());
        var voices=mod.Shouts.SelectMany(sh=>sh.WordsOfPower.Select(w=>w.Spell.FormKey));
        var soulSpells=List("YSMR_ShoutsFormListMagnitude",voices.Concat(magnitudeExtras).Distinct());
        // A Voice spell can consist entirely of untagged vanilla effects. Match its identity
        // on the Spell tab, plus the existing MagicShout route for spells from other authors.
        foreach(var (entry,exceptions) in new[]{(APerkEntryPointEffect.EntryType.ModSpellMagnitude,magnitudeExceptions),(APerkEntryPointEffect.EntryType.ModSpellDuration,durationExceptions)}) {
            var p=new PerkEntryPointModifyActorValue{EntryPoint=entry,PerkConditionTabCount=3,Priority=10,ActorValue=ActorValue.DragonSouls,Value=DragonSoulRate,Modification=PerkEntryPointModifyActorValue.ModificationType.MultiplyOnePlusAVMult};
            var keyword=new HasKeywordConditionData();keyword.Keyword.Link.SetTo(K("Skyrim",0x46B99));
            p.Conditions.Add(Tab(1,Cond(keyword,or:true),Cond(In(soulSpells.FormKey)),Cond(In(exceptions.FormKey),0)));perk.Effects.Add(p);
        }
    }
}
