// SPDX-License-Identifier: GPL-3.0-only
// Same license as ../../../builder/LICENSE.
using System.Security.Cryptography;
using System.Text.Json;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Binary.Parameters;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Strings;

if (args.Length != 5)
    throw new ArgumentException("Arguments: Ysmir.esp, GTS Spells Addon.esp, GTS Spells Throw Voice Tweak.esp, Skyrim.esm, output directory");

var paths = args.Take(4).Select(Path.GetFullPath).ToArray();
var outputDirectory = Path.GetFullPath(args[4]);
Directory.CreateDirectory(outputDirectory);
using var ysmir = SkyrimMod.CreateFromBinaryOverlay(paths[0], SkyrimRelease.SkyrimSE);
using var illusion = SkyrimMod.CreateFromBinaryOverlay(paths[1], SkyrimRelease.SkyrimSE);
using var tweak = SkyrimMod.CreateFromBinaryOverlay(paths[2], SkyrimRelease.SkyrimSE);
using var vanilla = SkyrimMod.CreateFromBinaryOverlay(paths[3], SkyrimRelease.SkyrimSE);
var patchKey = ModKey.FromFileName("Ysmir - Immersive Illusion Spells Patch.esp");
var patch = new SkyrimMod(patchKey, SkyrimRelease.SkyrimSE);
FormKey Skyrim(uint id) => new(ModKey.FromFileName("Skyrim.esm"), id);
void Require(bool condition, string message)
{
    if (!condition) throw new InvalidDataException(message);
}

Require(ysmir.ModKey.FileName.String == "Ysmir - Shout System Overhaul.esp", "Unexpected Ysmir filename.");
Require(illusion.ModKey.FileName.String == "GTS Spells Addon.esp", "Unexpected Illusion filename.");
Require(tweak.ModKey.FileName.String == "GTS Spells Throw Voice Tweak.esp", "Unexpected Throw Voice addon filename.");
var baseShout = ysmir.Shouts[Skyrim(0x7097F)];
var enhancedShout = tweak.Shouts[Skyrim(0x7097F)];
Require(baseShout.WordsOfPower.Count == 3 && enhancedShout.WordsOfPower.Count == 3, "Throw Voice must have three word slots.");
Require(baseShout.WordsOfPower.All(w => w.RecoveryTime == 5), "Ysmir's expected five-second baseline changed.");
Require(enhancedShout.WordsOfPower[0].Spell.FormKey == baseShout.WordsOfPower[0].Spell.FormKey, "Unexpected first-word behavior.");
Require(tweak.EnumerateMajorRecords().Count() == 1, "Re-audit the Throw Voice addon: its scope changed.");

var expectedSpells = new[] { Skyrim(0x7430F), new FormKey(illusion.ModKey, 0xD6C), new FormKey(illusion.ModKey, 0xD6D) };
for (int i = 0; i < 3; i++)
{
    Require(baseShout.WordsOfPower[i].Word.FormKey == enhancedShout.WordsOfPower[i].Word.FormKey, "Word identity changed.");
    Require(enhancedShout.WordsOfPower[i].Spell.FormKey == expectedSpells[i], "Illusion's Throw Voice mapping changed.");
}

var blind = illusion.MagicEffects[new FormKey(illusion.ModKey, 0xD6B)];
var lure = ysmir.MagicEffects[Skyrim(0x7430D)];
var stock = vanilla.Spells[Skyrim(0x7430F)];
var stockLure = vanilla.MagicEffects[lure.FormKey];
Require(blind.Keywords?.Any(k => k.FormKey == Skyrim(0x46B99)) == true, "Blind effect lost MagicShout: re-audit soul growth.");
Require(blind.VirtualMachineAdapter == null || blind.VirtualMachineAdapter.Scripts.Count == 0, "Blind effect gained a script: re-audit compatibility.");
Require(lure.TargetType == stock.TargetType && stock.TargetType == TargetType.TargetLocation &&
    lure.Archetype.Type == stockLure.Archetype.Type && lure.Projectile.IsNull &&
    lure.Explosion.FormKey == stockLure.Explosion.FormKey && stockLure.Explosion.FormKey == Skyrim(0x7430E),
    "The stock distraction must own the target-location impact.");
var carrier = illusion.Projectiles[blind.Projectile.FormKey];
Require(string.Equals(carrier.Model?.File.GivenPath, @"Effects\FXEmptyObject.nif", StringComparison.OrdinalIgnoreCase) &&
    carrier.Explosion.IsNull && blind.Explosion.IsNull && blind.BaseCost == 0 && blind.TargetType == stock.TargetType,
    "Re-audit the Illusion area carrier.");

// One impact handles empty surfaces as well as groups of actors. Keep the invisible
// missile for the radial hit, as with Skyrim's projectile-borne area spells.
var areaMissile = patch.Projectiles.DuplicateInAsNewRecord(carrier, new FormKey(patchKey, 0x802));
areaMissile.EditorID = "YSMR_ThrowVoiceAreaProjectile";
// The GTS missile cuts off at 3000 world units. Let the original spell's target range
// govern placement, including walls beyond that cutoff, using Skyrim's empty missile range.
areaMissile.Range = Math.Max(carrier.Range, vanilla.Projectiles[Skyrim(0x6F793)].Range);
var impact = patch.MagicEffects.DuplicateInAsNewRecord(lure, new FormKey(patchKey, 0x800));
impact.EditorID = "YSMR_ThrowVoiceAreaImpact";
impact.Projectile.SetTo(areaMissile.FormKey);
impact.BaseCost = 1;  // Select the unconditional impact over the zero-cost, conditional blind.
var areaBlind = patch.MagicEffects.DuplicateInAsNewRecord(blind, new FormKey(patchKey, 0x801));
areaBlind.EditorID = "YSMR_ThrowVoiceBlind";
areaBlind.Projectile.SetTo(areaMissile.FormKey);
areaBlind.HitVisuals.SetToNull();          // GTS uses FXNecroSkeletonMultiEffect on each recipient.
areaBlind.ImageSpaceModifier.SetToNull(); // The stock impact already supplies this once.
for (int i = 1; i < 3; i++)
{
    var spell = patch.Spells.DuplicateInAsNewRecord(illusion.Spells[expectedSpells[i]], expectedSpells[i]);
    Require(spell.Type == stock.Type && spell.Effects.Count == 2 &&
        spell.Effects[0].BaseEffect.FormKey == lure.FormKey && spell.Effects[0].Conditions.Count == 0 &&
        spell.Effects[1].BaseEffect.FormKey == blind.FormKey, "Unexpected GTS effect order or conditions.");
    spell.TargetType = stock.TargetType;
    spell.Flags |= (SpellDataFlag)1; // Manual zero cost preserves the free shout.
    spell.BaseCost = stock.BaseCost;
    spell.Effects[0].BaseEffect.SetTo(impact.FormKey);
    spell.Effects[1].BaseEffect.SetTo(areaBlind.FormKey);
}

var merged = patch.Shouts.DuplicateInAsNewRecord(baseShout, baseShout.FormKey);
for (int i = 1; i < 3; i++) merged.WordsOfPower[i].Spell.SetTo(expectedSpells[i]);
merged.Description = new TranslatedString(Language.English, enhancedShout.Description?.String ?? throw new InvalidDataException("Missing enhanced description."));

// Require the optional Throw Voice addon as well as both main mods so that
// dependency-based sorting always places this compatibility patch after it.
var masters = new[] { "Skyrim.esm", "Update.esm", "Dawnguard.esm", "Dragonborn.esm", "GTS Spells Addon.esp", "Ysmir - Shout System Overhaul.esp", "GTS Spells Throw Voice Tweak.esp" }
    .Select(name => ModKey.FromFileName(name)).ToArray();
patch.ModHeader.Flags |= SkyrimModHeader.HeaderFlag.Small;
patch.ModHeader.Author = ysmir.ModHeader.Author;
patch.ModHeader.Description = "Throw Voice for Ysmir 1.4.6 and Immersive Illusion Spells 1.3.1. All ranks use the Skyrim impact and distraction. Ranks two and three also blind nearby targets.";
foreach (var master in masters) patch.ModHeader.MasterReferences.Add(new MasterReference { Master = master });

var parents = ysmir.EnumerateMajorRecords().Concat(illusion.EnumerateMajorRecords()).ToDictionary(r => r.FormKey);
foreach (var link in merged.EnumerateFormLinks().Where(l => !l.FormKey.IsNull))
    Require(parents.ContainsKey(link.FormKey) || (link.FormKey.ModKey == vanilla.ModKey && vanilla.WordsOfPower.ContainsKey(link.FormKey)), "Unresolved link: " + link.FormKey);

var destination = Path.Combine(outputDirectory, patchKey.FileName.String);
patch.WriteToBinary(destination, new BinaryWriteParameters
{
    MastersListContent = MastersListContentOption.NoCheck,
    MastersListOrdering = new MastersListOrderingByLoadOrder(masters)
});
using var check = SkyrimMod.CreateFromBinaryOverlay(destination, SkyrimRelease.SkyrimSE);
Require(check.Shouts.Count == 1 && check.Spells.Count == 2 && check.MagicEffects.Count == 2 &&
    check.Projectiles.Count == 1 && check.EnumerateMajorRecords().Count() == 6, "Unexpected patch scope.");
Require(check.Shouts[Skyrim(0x7097F)].WordsOfPower.All(w => w.RecoveryTime == 5), "Written cooldown mismatch.");
var report = new
{
    version = "1.2.2",
    targets = new { ysmir = System.Text.RegularExpressions.Regex.Match(
        ysmir.ModHeader.Description ?? "", @"Ysmir - Shout System Overhaul (\d+\.\d+\.\d+)").Groups[1].Value,
        immersiveIllusionSpells = "1.3.1" },
    inputs = paths.Take(3).Select(p => new { file = Path.GetFileName(p), sha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant() }).ToArray(),
    output = Path.GetFileName(destination),
    sha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(destination))).ToLowerInvariant(),
    bytes = new FileInfo(destination).Length,
    masters = check.ModHeader.MasterReferences.Select(m => m.Master.ToString()).ToArray(),
    records = check.EnumerateMajorRecords().Count(),
    newRecords = check.MagicEffects.Count + check.Projectiles.Count,
    newScripts = 0,
    shout = check.Shouts[Skyrim(0x7097F)].FormKey.ToString(),
    words = check.Shouts[Skyrim(0x7097F)].WordsOfPower.Select(w => new { word = w.Word.FormKey.ToString(), spell = w.Spell.FormKey.ToString(), w.RecoveryTime }).ToArray(),
    validation = "Mutagen write/read and resolved direct references; separate binary verification required. No in-game test."
};
File.WriteAllText(Path.Combine(outputDirectory, "build.json"), JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
Console.WriteLine($"Built {report.output}: {report.bytes} bytes, {report.records} Throw Voice records.");
