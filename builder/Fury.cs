using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

sealed partial class YsmirBuild
{
    // Vanilla uses zero as its neutral weapon-speed AV. Normalized setups use one.
    // A permanent-value test on the recipient stays stable while temporary shouts refresh.
    MagicEffect NormalizedFuryEffect(MagicEffect normal) {
        normal.SecondActorValueWeight = 1;
        var normalized = (MagicEffect)Copy(normal, NewKey());
        normalized.EditorID = normal.EditorID + "Normalized";
        var speed = new GetPermanentActorValueConditionData { ActorValue = ActorValue.WeaponSpeedMult };
        normalized.Conditions.Add(Cond(speed, 0, CompareOperator.GreaterThan));
        normal.Conditions.Add(Cond(speed.DeepCopy(), 0, CompareOperator.LessThanOrEqualTo));
        return normalized;
    }

    // Mutually exclusive recipient conditions select exactly one magnitude and one set of visuals.
    static void FuryMagnitudes(Spell spell, MagicEffect normal, MagicEffect normalized, float bonus) {
        var slot = spell.Effects.Single();
        slot.BaseEffect.SetTo(normal.FormKey);
        slot.Data!.Magnitude = 1 + bonus;
        var alternative = slot.DeepCopy();
        alternative.BaseEffect.SetTo(normalized.FormKey);
        alternative.Data!.Magnitude = bonus;
        spell.Effects.Add(alternative);
    }

    void FuryAttackSpeed() {
        var perk = (Perk)Named("YSMR_DragonSoulPower");
        var eligible = (FormList)Named("YSMR_ShoutsFormListMagnitude");
        var fixedMagnitudeSpells = (FormList)Named("YSMR_FixedMagnitudeSpells");
        var keyword = (Keyword)Named("YSMR_ElementalFuryActive");
        var originalBuff = Orig<IMagicEffectGetter>("Dragonborn", 0x3CECE);
        var nativeSpeed = Orig<IMagicEffectGetter>("Skyrim", 0x108A3E);
        var ally = (MagicEffect)Copy(originalBuff, NewKey());
        ally.EditorID = "YSMR_BattleFuryAllySpeed";
        // Keep Battle Fury's own art, menu object and impact. Borrow only the dual
        // weapon-speed modifier; Dual Flurry's perk marker belongs to its skill tree.
        ally.Archetype = nativeSpeed.Archetype.DeepCopy();
        ally.SecondActorValue = nativeSpeed.SecondActorValue;
        ally.MagicSkill = nativeSpeed.MagicSkill;
        ally.Description = Txt("Attack faster for <dur> seconds.");
        ally.CastType = CastType.FireAndForget;
        ally.TargetType = TargetType.TargetActor;
        ally.Conditions.Clear();
        ally.Flags = MagicEffect.Flag.Recover | MagicEffect.Flag.NoArea | MagicEffect.Flag.NoHitEvent
            | MagicEffect.Flag.DispelWithKeywords | MagicEffect.Flag.PowerAffectsDuration | MagicEffect.Flag.PowerAffectsMagnitude;
        ally.Keywords = new() { new FormLink<IKeywordGetter>(keyword.FormKey) };
        var weaponSound = mod.MagicEffects[K("Dragonborn", 0x200C8)].Sounds!;
        ally.Sounds = new();
        foreach (var sound in weaponSound) ally.Sounds.Add(sound.DeepCopy());
        var normalizedAlly = NormalizedFuryEffect(ally);

        var selfRanks = Words("Skyrim", 0x32921).ToArray();
        var allyRanks = Words("Dragonborn", 0x2AD09).ToArray();
        float[] bonuses = [.30f, .50f, .70f];
        for (int i = 0; i < bonuses.Length; i++) {
            int rank = i + 1;
            float bonus = bonuses[i];
            var self = selfRanks[i];
            var selfEffect = mod.MagicEffects[self.Effects.Single().BaseEffect.FormKey];
            FuryMagnitudes(self, selfEffect, NormalizedFuryEffect(selfEffect), bonus);

            var voice = allyRanks[i];
            var buff = Spell("YSMR_BattleFuryAllySpell" + rank, TargetType.TargetActor);
            buff.Name = voice.Name?.DeepCopy();
            buff.MenuDisplayObject.SetTo(voice.MenuDisplayObject.FormKey);
            buff.Effects.Add(Eff(ally.FormKey, duration: (uint)(60 * rank)));
            FuryMagnitudes(buff, ally, normalizedAlly, bonus);
            eligible.Items.Add(new FormLink<ISkyrimMajorRecordGetter>(buff.FormKey));

            // Preserve the original area delivery and release audio of this rank. Weapon
            // restrictions belong on the recipient, so an unarmed player can still help a follower.
            var outer = voice.Effects.Single();
            var relay = (MagicEffect)Copy(mod.MagicEffects[outer.BaseEffect.FormKey], NewKey());
            relay.EditorID = "YSMR_BattleFuryAllyCast" + rank;
            relay.Flags |= MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude;
            relay.Flags &= ~MagicEffect.Flag.PowerAffectsMagnitude;
            relay.Conditions.Clear();
            foreach (var rule in originalBuff.Conditions) {
                if (rule.Data is not (IHasKeywordConditionDataGetter or IIsUndeadConditionDataGetter)) continue;
                // A friendly commanded combatant may use the shout even if it is undead or Daedric.
                relay.Conditions.Add(Cond(new IsCommandedActorConditionData(), or: true));
                relay.Conditions.Add(rule.DeepCopy());
            }
            relay.VirtualMachineAdapter = null;
            Prop(Script(relay, "YSMR_BattleFury"), "AllyBuff", buff.FormKey);
            outer.BaseEffect.SetTo(relay.FormKey);
            outer.Conditions.Clear();

            foreach (var spell in new[] { self, buff })
                fixedMagnitudeSpells.Items.Add(new FormLink<ISkyrimMajorRecordGetter>(spell.FormKey));
            // Add b*0.025*souls to the stored base (1+b, or b for normalized actors).
            // Duration still uses the ordinary multiplier; NPC casts have no player perk.
            var extra = new PerkEntryPointModifyActorValue {
                EntryPoint = APerkEntryPointEffect.EntryType.ModSpellMagnitude, PerkConditionTabCount = 3,
                Priority = 10, ActorValue = ActorValue.DragonSouls, Value = bonus * .025f,
                Modification = PerkEntryPointModifyActorValue.ModificationType.AddAVMult
            };
            extra.Conditions.Add(Tab(1, Cond(Is(self.FormKey), or: true), Cond(Is(buff.FormKey))));
            perk.Effects.Add(extra);
        }
    }
}
