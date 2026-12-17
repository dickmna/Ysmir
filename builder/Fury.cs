using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

sealed partial class YsmirBuild
{
    static readonly string[] FuryMasks = ["Wind", "Fire", "Frost", "FrostFire", "Shock", "FireShock", "FrostShock", "Chaos"];

    List<FormKey> FuryVisuals(MagicEffect carrier) {
        var signals = new List<FormKey>();
        var effects = new List<FormKey>();
        var handLists = new List<FormKey>();
        FormKey Hand(string name) {
            var art = new ArtObject(NewKey(), SkyrimRelease.SkyrimSE) {
                EditorID = "YSMR_FuryArt" + name, Type = ArtObject.TypeEnum.MagicHitEffect,
                Model = new Model { File = $@"ysmir\fury\{name}.nif" }
            };
            mod.ArtObjects.Add(art);
            var fx = new VisualEffect(NewKey(), SkyrimRelease.SkyrimSE) { EditorID = "YSMR_FuryFX" + name };
            fx.EffectArt.SetTo(art.FormKey);
            mod.VisualEffects.Add(fx);
            return fx.FormKey;
        }
        var burst = mod.MagicEffects[M(K(EF, 0x800))].Sounds!.Single(x => x.Type == MagicEffect.SoundType.Release);
        for (int mask = 0; mask < FuryMasks.Length; mask++) {
            var label = FuryMasks[mask];
            handLists.Add(List("YSMR_FuryHands" + label, new[] { Hand(label+"R"), Hand(label+"L") }).FormKey);
            var state = Spell("YSMR_FuryDisplay" + FuryMasks[mask], TargetType.Self);
            var signal = Effect("YSMR_FuryDisplayEffect" + FuryMasks[mask], MagicEffectArchetype.TypeEnum.Script);
            signal.Flags |= MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.NoHitEvent;
            // The old release sound belongs to a successful burst, never to a camera change.
            if (mask != 0) signal.Sounds = new() { burst.DeepCopy() };
            state.Effects.Add(Eff(signal.FormKey));
            signals.Add(state.FormKey);
            effects.Add(signal.FormKey);
        }
        // A single visual per hand follows the weapon node in either view.
        var life = Script(carrier, "YSMR_ElementalFury");
        Prop(life, "RankKeyword", Named("YSMR_FuryRankKeyword").FormKey);
        Prop(life, "Signals", List("YSMR_FuryDisplaySignals", effects).FormKey);
        Prop(life, "ArtByMask", List("YSMR_FuryArtByMask", handLists).FormKey);
        return signals;
    }

    // Older saves may still hold one of the two mutually exclusive speed modifiers.
    void PreserveFurySpeed(MagicEffect normal) {
        normal.SecondActorValueWeight = 1;
        var normalized = (MagicEffect)Copy(normal, NewKey());
        normalized.EditorID += "Normalized";
        var speed = new GetPermanentActorValueConditionData { ActorValue = ActorValue.WeaponSpeedMult };
        normalized.Conditions.Add(Cond(speed, 0, CompareOperator.GreaterThan));
        normal.Conditions.Add(Cond(speed.DeepCopy(), 0, CompareOperator.LessThanOrEqualTo));
    }

    void FuryAttackSpeed() {
        var perk = (Perk)Named("YSMR_DragonSoulPower");
        var eligible = (FormList)Named("YSMR_ShoutsFormListMagnitude");
        var fixedMag = (FormList)Named("YSMR_FixedMagnitudeSpells");
        var fixedTime = (FormList)Named("YSMR_FixedDurationSpells");
        var carrierKey = K("Skyrim", 0x2C56F);
        var carrier = (MagicEffect)Copy(official[carrierKey], carrierKey);
        var enchantKey = ((MagicEffectEnhanceWeaponArchetype)carrier.Archetype).Association.FormKey;
        var enchant = (ObjectEffect)Copy(official[enchantKey], enchantKey);
        // The hand models replace only EnchantArt. Keep the vanilla EnchantShader on
        // both records: its ambient sound supplies the sustained weapon wind.
        enchant.Flags |= ObjectEffect.Flag.NoAutoCalc;
        enchant.EnchantmentCost = 0;
        var weaponHit = EditEffect(enchant.Effects.Single().BaseEffect.FormKey);
        weaponHit.EnchantArt.SetToNull();
        carrier.EnchantArt.SetToNull();
        carrier.Flags |= MagicEffect.Flag.PowerAffectsDuration; // Preserve MagicShout without dispelling unrelated shouts.
        var active = (Keyword)Named("YSMR_ElementalFuryActive");
        carrier.Keywords ??= new();
        carrier.Keywords.Add(active.ToLink());

        var rankKeyword = new Keyword(NewKey(), SkyrimRelease.SkyrimSE) { EditorID = "YSMR_FuryRankKeyword" };
        mod.Keywords.Add(rankKeyword);
        var views = FuryVisuals(carrier);
        var weaponSpeed = new Keyword(NewKey(), SkyrimRelease.SkyrimSE) { EditorID = "YSMR_FuryWeaponSpeed" };
        mod.Keywords.Add(weaponSpeed);
        carrier.Keywords.Add(weaponSpeed.ToLink());
        var ranks = new List<FormKey>();
        float[] bonuses = [.3f, .5f, .7f];
        var selfRanks = Words("Skyrim", 0x32921).ToArray();
        var allyRanks = Words("Dragonborn", 0x2AD09).ToArray();
        var originalBuff = Orig<IMagicEffectGetter>("Dragonborn", 0x3CECE);
        var ally = (MagicEffect)Copy(originalBuff, NewKey());
        ally.EditorID = "YSMR_BattleFuryWeaponBuff";
        ally.TargetType = TargetType.TargetActor;
        ally.Flags |= MagicEffect.Flag.PowerAffectsDuration | MagicEffect.Flag.PowerAffectsMagnitude;
        // Receiver restrictions are checked by the relay on each actor before this single buff.
        ally.Conditions.Clear();
        ally.Flags |= MagicEffect.Flag.DispelWithKeywords;
        ally.Keywords = new() { weaponSpeed.ToLink() };
        // Old saves can still contain an active normalized actor-value modifier.
        var retiredAlly = (MagicEffect)Copy(originalBuff, NewKey());
        retiredAlly.EditorID = "YSMR_BattleFuryAllySpeed";
        var dual = Orig<IMagicEffectGetter>("Skyrim", 0x108A3E);
        retiredAlly.Archetype = dual.Archetype.DeepCopy();
        retiredAlly.SecondActorValue = dual.SecondActorValue;
        retiredAlly.MagicSkill = dual.MagicSkill;
        retiredAlly.Description = Txt("Attack faster for <dur> seconds.");
        retiredAlly.CastType = CastType.FireAndForget;
        retiredAlly.TargetType = TargetType.TargetActor;
        retiredAlly.Conditions.Clear();
        retiredAlly.Flags = MagicEffect.Flag.Recover | MagicEffect.Flag.NoArea | MagicEffect.Flag.NoHitEvent
            | MagicEffect.Flag.DispelWithKeywords | MagicEffect.Flag.PowerAffectsDuration | MagicEffect.Flag.PowerAffectsMagnitude;
        retiredAlly.Keywords = new() { active.ToLink() };
        retiredAlly.Sounds = new();
        foreach (var sound in mod.MagicEffects[K("Dragonborn", 0x200C8)].Sounds!) retiredAlly.Sounds.Add(sound.DeepCopy());
        PreserveFurySpeed(retiredAlly);
        // Keep the 1.4.15 receiver release; the outer shout already carries the thunder.
        ally.Sounds = new();
        foreach (var sound in retiredAlly.Sounds) ally.Sounds.Add(sound.DeepCopy());
        for (int i = 0; i < 3; i++) {
            int rank = i + 1;
            var self = selfRanks[i];
            var entry = self.Effects.Single();
            var old = mod.MagicEffects[entry.BaseEffect.FormKey];
            PreserveFurySpeed(old);
            if (i == 0) {
                carrier.MenuDisplayObject.SetTo(old.MenuDisplayObject.FormKey);
                carrier.Sounds = new();
                foreach (var sound in old.Sounds ?? []) carrier.Sounds.Add(sound.DeepCopy());
                // The shared Thunder B descriptor plays Storm Voice for other shouts.
                BindSound(carrier, MagicEffect.SoundType.OnHit, Named("YSMR_SFX_UnrelentingForceB").FormKey);
            }
            entry.BaseEffect.SetTo(carrierKey);
            var marker = Effect("YSMR_FuryRank" + rank, MagicEffectArchetype.TypeEnum.Script);
            marker.Flags |= MagicEffect.Flag.DispelWithKeywords | MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.PowerAffectsDuration;
            marker.Keywords = new() { rankKeyword.ToLink(), weaponSpeed.ToLink() };
            // This effect must run first for recasts. Give it the original release
            // and screen cue, plus the 1.4.15 self burst. OnHit belongs only to
            // the speed effect. Haknir also casts that effect on its own.
            marker.Sounds = new() { old.Sounds!.Single(s => s.Type == MagicEffect.SoundType.Release).DeepCopy() };
            marker.ImageSpaceModifier.SetTo(old.ImageSpaceModifier.FormKey);
            marker.HitEffectArt.SetTo(old.HitEffectArt.FormKey);
            ranks.Add(marker.FormKey);
            var markerSlot = entry.DeepCopy();
            markerSlot.BaseEffect.SetTo(marker.FormKey);
            markerSlot.Data!.Magnitude = 0;
            // Clear the preceding rank and its speed before adding the shared vanilla carrier.
            self.Effects.Insert(0, markerSlot);

            var voice = allyRanks[i];
            var outer = voice.Effects.Single();
            var buff = Spell("YSMR_BattleFuryAllySpell" + rank, TargetType.TargetActor);
            buff.Name = voice.Name?.DeepCopy();
            buff.MenuDisplayObject.SetTo(voice.MenuDisplayObject.FormKey);
            buff.Effects.Add(Eff(ally.FormKey, entry.Data!.Magnitude, duration: (uint)(60 * rank)));
            eligible.Items.Add(buff.ToLink<ISkyrimMajorRecordGetter>());
            var relay = (MagicEffect)Copy(mod.MagicEffects[outer.BaseEffect.FormKey], NewKey());
            relay.EditorID = "YSMR_BattleFuryAllyCast" + rank;
            relay.Flags |= MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude;
            relay.Flags &= ~MagicEffect.Flag.PowerAffectsMagnitude;
            relay.Conditions.Clear();
            foreach (var condition in originalBuff.Conditions) {
                if (condition.Data is not (IHasKeywordConditionDataGetter or IIsUndeadConditionDataGetter)) continue;
                relay.Conditions.Add(Cond(new IsCommandedActorConditionData(), or: true));
                relay.Conditions.Add(condition.DeepCopy());
            }
            relay.VirtualMachineAdapter = null;
            Prop(Script(relay, "YSMR_BattleFury"), "AllyBuff", buff.FormKey);
            outer.BaseEffect.SetTo(relay.FormKey);
            outer.Conditions.Clear();

            // Scale only the bonus, not the neutral 1.0 in the original EnhanceWeapon magnitude.
            foreach (var spell in new[] { self, buff }) fixedMag.Items.Add(spell.ToLink<ISkyrimMajorRecordGetter>());
            var extra = new PerkEntryPointModifyActorValue {
                EntryPoint = APerkEntryPointEffect.EntryType.ModSpellMagnitude, PerkConditionTabCount = 3,
                Priority = 10, ActorValue = ActorValue.DragonSouls, Value = bonuses[i] * DragonSoulRate,
                Modification = PerkEntryPointModifyActorValue.ModificationType.AddAVMult
            };
            extra.Conditions.Add(Tab(1, Cond(Is(self.FormKey), or: true), Cond(Is(buff.FormKey))));
            perk.Effects.Add(extra);
        }
        FuryChaos(enchant, ranks, views);
        eligible.Items.Add(enchant.ToLink<ISkyrimMajorRecordGetter>());
        fixedTime.Items.Add(enchant.ToLink<ISkyrimMajorRecordGetter>());
    }

    static ConditionFloat HasFuryEffect(FormKey key, bool caster = false, bool present = true, bool or = false) {
        var condition = new HasMagicEffectConditionData();
        condition.MagicEffect.Link.SetTo(key);
        if (caster) condition.RunOnType = Condition.RunOnType.Target;
        return Cond(condition, present ? 1 : 0, or: or);
    }

    void FuryChaos(ObjectEffect enchant, List<FormKey> ranks, List<FormKey> visuals) {
        // Native fire-and-forget MGEF conditions are evaluated in effect order. Use a
        // separate short-lived receipt for each roll so a previous hit's damage-over-time
        // never has to be cancelled or mistaken for this hit. No script makes a damage roll.
        var rollsKey = new Keyword(NewKey(), SkyrimRelease.SkyrimSE) { EditorID = "YSMR_FuryRollKeyword" };
        mod.Keywords.Add(rollsKey);
        var reset = Effect("YSMR_FuryResetRolls", MagicEffectArchetype.TypeEnum.Script, TargetType.Touch);
        reset.Flags |= MagicEffect.Flag.DispelWithKeywords | MagicEffect.Flag.NoHitEvent | MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude;
        reset.Keywords = new() { rollsKey.ToLink() };
        enchant.Effects.Add(Eff(reset.FormKey));

        // Each contact applies on the victim. "Target" in its MGEF condition is the attacker.
        void RequireShout(MagicEffect effect) {
            for (int rank = 0; rank < ranks.Count; rank++)
                effect.Conditions.Add(HasFuryEffect(ranks[rank], caster: true, or: rank+1 < ranks.Count));
        }
        RequireShout(reset);
        var templates = new[] { 0x2C46Eu, 0x2C470u, 0x2C472u }
            .Select(id => Orig<IObjectEffectGetter>("Dragonborn", id)).ToArray();
        var rolls = new List<FormKey>();
        for (int bit = 0; bit < 3; bit++) {
            var original = (IMagicEffectGetter)official[templates[0].Effects[bit].BaseEffect.FormKey];
            var roll = Effect("YSMR_FuryRoll" + FuryMasks[1 << bit], MagicEffectArchetype.TypeEnum.Script, TargetType.Touch);
            roll.Flags |= MagicEffect.Flag.NoHitEvent | MagicEffect.Flag.NoMagnitude;
            roll.Keywords = new() { rollsKey.ToLink() };
            RequireShout(roll);
            roll.Conditions.Add(original.Conditions.Single(c => c.Data is IGetRandomPercentConditionDataGetter).DeepCopy());
            enchant.Effects.Add(Eff(roll.FormKey, duration: 1));
            rolls.Add(roll.FormKey);
        }
        for (int rank = 0; rank < ranks.Count; rank++) {
            for (int bit = 0; bit < 3; bit++) {
                var hit = templates[rank].Effects[bit].DeepCopy();
                var damage = (MagicEffect)Copy(official[hit.BaseEffect.FormKey], NewKey());
                damage.EditorID = "YSMR_FuryChaos" + FuryMasks[1 << bit] + (rank+1);
                // Keep 1.4.15 target art and impact audio, and the Chaos damage values.
                var source = mod.MagicEffects[M(K(EF, 0x803u + 0x10u * (uint)bit))];
                damage.BaseCost = 0;
                damage.EnchantShader.SetToNull();
                damage.HitShader.SetTo(source.HitShader.FormKey);
                damage.CastingLight.SetTo(source.CastingLight.FormKey);
                damage.CastingArt.SetTo(source.CastingArt.FormKey);
                damage.ImpactData.SetTo(source.ImpactData.FormKey);
                damage.Projectile.SetTo(source.Projectile.FormKey);
                damage.Conditions.Remove(damage.Conditions.Single(c => c.Data is IGetRandomPercentConditionDataGetter));
                damage.Conditions.Add(HasFuryEffect(ranks[rank], caster: true));
                damage.Conditions.Add(HasFuryEffect(rolls[bit]));
                damage.Keywords!.Add(new FormLink<IKeywordGetter>(K("Skyrim", 0x46B99)));
                hit.BaseEffect.SetTo(damage.FormKey);
                enchant.Effects.Add(hit);
            }
        }
        // Snapshot the same receipts during contact, before another weapon hit can replace
        // them. The sole script operation forwards the selected appearance to the wielder.
        for (int mask = 0; mask < visuals.Count; mask++) {
            var show = Effect("YSMR_FuryContact" + FuryMasks[mask], MagicEffectArchetype.TypeEnum.Script, TargetType.Touch);
            show.Flags |= MagicEffect.Flag.NoHitEvent | MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude;
            RequireShout(show);
            for (int bit = 0; bit < 3; bit++)
                show.Conditions.Add(HasFuryEffect(rolls[bit], present: (mask & (1 << bit)) != 0));
            Prop(Script(show, "YSMR_ElementalFury"), "Signal", visuals[mask]);
            enchant.Effects.Add(Eff(show.FormKey));
        }
    }
}
