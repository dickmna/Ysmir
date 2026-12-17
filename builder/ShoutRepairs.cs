using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

sealed partial class YsmirBuild
{
    void ShoutRepairs()
    {
        foreach (var spell in Words("Skyrim", 0x5196A).Append(EditSpell(K("Dawnguard", 0x30D5))))
            spell.Flags |= SpellDataFlag.NoAbsorbOrReflect;

        var ethereal = EditEffect(K("Skyrim", 0x64D68)).VirtualMachineAdapter!.Scripts;
        ethereal.Remove(ethereal.Single(s => s.Name.Equals("magicimodbeginloopend", StringComparison.OrdinalIgnoreCase)
            && s.Properties.Count == 0));
        foreach (var id in new uint[] { 0x562EA, 0x562EB })
            EditEffect(K("Skyrim", id)).Flags |= MagicEffect.Flag.NoDeathDispel | MagicEffect.Flag.NoRecast
                | MagicEffect.Flag.NoArea | MagicEffect.Flag.GoryVisuals;
        EditEffect(K("Skyrim", 0x5D171)).MagicSkill = ActorValue.None;

        // The shared race supplies the elemental resistances, waterwalking and melee attacks.
        var wyrmKey = K("Dragonborn", 0x1F990);
        var wyrm = (Npc)Copy(official[wyrmKey], wyrmKey);
        wyrm.DefaultPackageList.SetTo(K("Skyrim", 0xEB249));
        wyrm.AIData.Aggression = ft.Npcs[wyrmKey].AIData.Aggression;
        var breath = K("Skyrim", 0xF810A);
        var iceStorm = K("Skyrim", 0xDD607);
        var powers = wyrm.ActorEffect!;
        powers.RemoveAll(power => power.FormKey == breath || power.FormKey == iceStorm);
        if (powers.Count == 0) wyrm.ActorEffect = null;

        void TagShout(MagicEffect effect)
        {
            effect.Flags &= ~MagicEffect.Flag.DispelWithKeywords;
            var key = K("Skyrim", 0x46B99);
            effect.Keywords ??= new();
            if (!effect.Keywords.Any(k => k.FormKey == key))
                effect.Keywords.Add(new FormLink<IKeywordGetter>(key));
        }
        foreach (var id in new uint[] { 0x200BD, 0x28EBB, 0x200BF })
        {
            var cyclone = EditEffect(K("Dragonborn", id));
            TagShout(cyclone);
            cyclone.Sounds!.RemoveAll(s => s.Type != MagicEffect.SoundType.Release);
        }
        TagShout(EditEffect(K("Dragonborn", 0x3CECD)));
        foreach (var rank in Enumerable.Range(1, 3))
            TagShout((MagicEffect)Named("YSMR_BattleFuryAllyCast" + rank));

        // The shader is shared. Check the active carrier or enchantment, never a rank marker.
        var loop = mod.SoundDescriptors[K("Skyrim", 0x5A6F6)];
        loop.Conditions.Add(Cond(new IsWeaponOutConditionData(), 0, CompareOperator.NotEqualTo));
        loop.Conditions.Add(HasFuryEffect(K("Skyrim", 0x2C56F), or:true));
        loop.Conditions.Add(HasFuryEffect(Named("YSMR_BattleFuryWeaponBuff").FormKey, or:true));
        var speed = new HasMagicEffectKeywordConditionData();
        speed.Keyword.Link.SetTo(K("Skyrim", 0x10E2B4));
        loop.Conditions.Add(Cond(speed));
    }

    void ConjureAncients()
    {
        // Keep one native cast and one dispel. Separate base effects avoid recast replacement.
        var spell = (Spell)Named("YSMR_Aspect_dlc2DBConjureAncientsCastBodySpell");
        spell.Flags |= SpellDataFlag.NoAbsorbOrReflect;
        var first = spell.Effects.Single();
        var body = mod.MagicEffects[first.BaseEffect.FormKey];
        for (int extra = 1; extra <= 4; extra++)
        {
            var effect = (MagicEffect)Copy(body, NewKey());
            effect.EditorID = $"YSMR_ConjureAncient{extra + 1}";
            var slot = first.DeepCopy();
            slot.BaseEffect.SetTo(effect.FormKey);
            slot.Conditions.Add(Cond(new GetActorValueConditionData { ActorValue = ActorValue.DragonSouls },
                5 * extra, CompareOperator.GreaterThanOrEqualTo));
            spell.Effects.Add(slot);
        }

        // Ritual Stone's spell-filtered Mod Commanded Actor Limit, scoped to this cast alone.
        var ritual = Orig<IPerkGetter>("Skyrim", 0x106092);
        var limit = ritual.Effects.OfType<IPerkEntryPointModifyValueGetter>().Single().DeepCopy();
        limit.Value = 5;
        limit.Conditions.Clear();
        limit.Conditions.Add(Tab(1, Cond(Is(spell.FormKey))));
        mod.Perks[K("Dragonborn", 0x1DF9B)].Effects.Add(limit);
    }
}
