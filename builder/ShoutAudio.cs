using Mutagen.Bethesda;
using Mutagen.Bethesda.Archives;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Assets;
using Mutagen.Bethesda.Skyrim;
using Mutagen.Bethesda.Skyrim.Assets;
using System.Security.Cryptography;
using System.Text.Json;

sealed partial class YsmirBuild
{
    sealed record AudioFile(string path, string source, string original, string sha256);

    static string SoundPath(string path)
    {
        var relative = path.Replace('\\', '/').TrimStart('/').ToLowerInvariant();
        if (relative.StartsWith("data/")) relative = relative[5..];
        return relative.StartsWith("sound/") ? relative : "sound/" + relative;
    }

    static void BindSound(MagicEffect effect, MagicEffect.SoundType phase, FormKey descriptor)
    {
        effect.Sounds ??= new();
        var slot = effect.Sounds.SingleOrDefault(s => s.Type == phase);
        if (slot == null) effect.Sounds.Add(slot = new MagicEffectSound { Type = phase });
        slot.Sound.SetTo(descriptor);
    }

    void ShoutAudio()
    {
        const string stock = "skyrim", frost = "airgetlam", storm = "stormvoice";
        const MagicEffect.SoundType release = MagicEffect.SoundType.Release;
        var airFolder = Environment.GetEnvironmentVariable("YSMIR_AIRGETLAM")!;
        var stormFolder = Environment.GetEnvironmentVariable("YSMIR_STORM_VOICE")!;
        var previousMix = Environment.GetEnvironmentVariable("YSMIR_PREVIOUS_AUDIO_PLUGIN");
        var stormMod = Load(previousMix ?? Path.Combine(stormFolder, "storm voice shout sfx.esp"));
        var stockArchive = Archive.CreateReader(GameRelease.SkyrimSE, Path.Combine(game, "Skyrim - Sounds.bsa"));
        var stockFiles = stockArchive.Files.ToDictionary(f => SoundPath(f.Path));
        var package = Path.Combine(root, "package");
        var samples = new SortedDictionary<string, AudioFile>(StringComparer.Ordinal);
        var sounds = new Dictionary<string, FormKey>();

        void WriteSamples(SoundDescriptor sound, string source, IEnumerable<string> originals)
        {
            sound.SoundFiles.Clear();
            foreach (var original in originals)
            {
                var dest = $"sound/fx/ysmir/{source}/{Path.GetFileName(original)}";
                if (!samples.TryGetValue(dest, out var previous))
                {
                    var bytes = source == stock ? stockFiles[original].GetBytes()
                        : File.ReadAllBytes(Path.Combine(source == frost ? airFolder : stormFolder, original));
                    var path = Path.Combine(package, dest);
                    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                    File.WriteAllBytes(path, bytes);
                    samples.Add(dest, new AudioFile(dest, source, original,
                        Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant()));
                }
                else if (original != previous.original) throw new InvalidDataException($"Ambiguous sound path: {dest}");
                sound.SoundFiles.Add(new AssetLink<SkyrimSoundAssetType>(@"Data\" + dest.Replace('/', '\\')));
            }
        }

        string[] FilesOf(ISoundDescriptorGetter sound) =>
            sound.SoundFiles?.Select(f => SoundPath(f.GivenPath)).ToArray() ?? [];

        FormKey PrivateSound(ISoundDescriptorGetter template, string name, string source, string[]? files = null)
        {
            var id = "YSMR_SFX_" + name;
            if (sounds.TryGetValue(id, out var key)) return key;
            var sound = (SoundDescriptor)Copy(template, NewKey());
            sound.EditorID = id;
            WriteSamples(sound, source, files ?? FilesOf(template));
            sounds.Add(id, sound.FormKey);
            return sound.FormKey;
        }

        ISoundDescriptorGetter SkyrimSound(uint id) => Orig<ISoundDescriptorGetter>("Skyrim", id);
        // Private paths keep a general shout replacer from changing these releases or flights.
        // Unrelenting Force also shares its three thunder descriptors with other player shouts.
        var flight = PrivateSound(SkyrimSound(0x7F8E5), "BreathFlight", stock);
        var fireLoop = PrivateSound(SkyrimSound(0x3EF56), "FireBreathLoop", stock);
        foreach (var (family, source, ids) in new[] {
            ("FireBreath", stock, new uint[] { 0x20E16, 0x562EA, 0x562EB }),
            ("FrostBreath", frost, new uint[] { 0x5D16F, 0x5D170, 0x5D171 }),
            ("UnrelentingForce", stock, new uint[] { 0x13E08, 0x7F82E, 0x7F82F })
        })
        {
            for (var i = 0; i < ids.Length; i++)
            {
                var effect = mod.MagicEffects[K("Skyrim", ids[i])];
                var name = family + (char)('A' + i);
                var original = ft.MagicEffects[effect.FormKey].Sounds!.Single(s => s.Type == release).Sound.FormKey;
                BindSound(effect, release, PrivateSound((ISoundDescriptorGetter)official[original], name, source));
                if (family == "FireBreath") BindSound(effect, MagicEffect.SoundType.ConcentrationCastLoop, fireLoop);
                var projectile = (Projectile)Copy(official[effect.Projectile.FormKey], NewKey());
                projectile.EditorID = "YSMR_" + name + "Projectile";
                // The three original push-flight descriptors have identical samples and mix.
                var flightSound = family == "UnrelentingForce"
                    ? PrivateSound(SkyrimSound(0x3C80F), "UnrelentingForceFlight", stock)
                    : flight;
                projectile.Sound.SetTo(flightSound);
                effect.Projectile.SetTo(projectile.FormKey);
            }
        }

        // Storm Voice supplies a dedicated descriptor (including its mix) for each Dragon Aspect rank.
        uint[] aspect = [0x1DF90, 0x21730, 0x21731];
        for (var i = 0; i < aspect.Length; i++)
        {
            var name = "DragonAspect" + (char)('A' + i);
            var template = previousMix == null
                ? stormMod.SoundDescriptors[new FormKey(stormMod.ModKey, 0x806u + (uint)i)]
                : stormMod.SoundDescriptors.Single(s => s.EditorID == "YSMR_SFX_" + name);
            // A prior release has the same mix with private WAV paths. Recover the
            // input paths by filename under the supplied sound folder.
            var files = previousMix == null ? FilesOf(template) : FilesOf(template).Select(p =>
                SoundPath(Path.GetRelativePath(stormFolder, Directory.EnumerateFiles(
                    Path.Combine(stormFolder, "sound"), Path.GetFileName(p), SearchOption.AllDirectories).Single()))).ToArray();
            BindSound(mod.MagicEffects[K("Dragonborn", aspect[i])], release,
                PrivateSound(template, name, storm, files));
        }

        // The table selects the main effect's release for each word rank.
        var windFiles = Enumerable.Range(1, 3).Select(i => $"sound/fx/shout_is/whirlwind/shout_whirlwind_{i:000}.wav").ToArray();
        PrivateSound(SkyrimSound(0x3F2EB), "Cyclone", storm, windFiles);
        var releases=JsonSerializer.Deserialize<Dictionary<string,string[]>>(
            File.ReadAllText(Path.Combine(root,"inputs","shout-release-sounds.json")))!;
        foreach(var (master,id) in PlayerShouts) {
            int rank=0;
            foreach(var voice in Words(master,id)) {
                var cue=releases[$"{master}.esm:{id:X6}"][rank++];
                var parts=cue.Split(':');
                var sound=parts.Length==1?sounds[cue]:K(parts[0],Convert.ToUInt32(parts[1],16));
                var first=voice.Effects[0].BaseEffect.FormKey;
                var owner=mod.MagicEffects.TryGetValue(first,out var e)?e:EditEffect(first);
                BindSound(owner,release,sound);
            }
        }
        // Skyrim plays a second release on the caster as well as the ranked
        // release on the storm effect. Keep both on the original Skyrim WAVs.
        foreach(var voice in Words("Skyrim",0x7097D)) {
            var self = EditEffect(voice.Effects[1].BaseEffect.FormKey);
            BindSound(self, release, sounds["YSMR_SFX_UnrelentingForceC"]);
        }
        // Battle Fury's allied weapon enchantment keeps its original release.
        var enchant=Orig<IObjectEffectGetter>("Dragonborn",0x200C7);
        BindSound(EditEffect(enchant.Effects[0].BaseEffect.FormKey),release,K("Skyrim",0xA28C4));
        // The ordinary shouts already point at the correct vanilla descriptors. Change their
        // sample paths once, retaining each descriptor's mix and every existing sound slot.
        // Projectiles and the weapon shader also use these sounds. Keep the shared Thunder C
        // override for other callers now that Clear Skies uses the private vanilla sample.
        var shared = mod.MagicEffects.SelectMany(e => e.Sounds ?? [])
            .Select(s => s.Sound.FormKey)
            .Concat(new uint[] { 0x3C80F, 0x3C86B, 0x3C86C, 0x5A6F6, 0xA0F54 }.Select(id => K("Skyrim", id)))
            .Distinct().ToArray();
        foreach (var key in shared)
        {
            if (official.GetValueOrDefault(key) is not ISoundDescriptorGetter template) continue;
            var files = FilesOf(template);
            if (files.Length == 0 || !files.All(f => File.Exists(Path.Combine(stormFolder, f)))) continue;
            var sound = mod.SoundDescriptors.TryGetValue(key, out var existing)
                ? existing : (SoundDescriptor)Copy(template, key);
            WriteSamples(sound, storm, files);
        }

        // Original dialogue INFOs resolve FUZ under their owning master and voice type.
        // Naming the voice BSA after our ESP lets Skyrim mount those exact paths natively.
        var voiceName = Path.ChangeExtension(output.FileName.String, ".bsa");
        var voiceHash = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(Path.Combine(package, voiceName)))).ToLowerInvariant();
        var report = new { voices = new { path = voiceName, sha256 = voiceHash }, samples = samples.Values };
        File.WriteAllText(Path.Combine(root, "reports", "shout-audio.json"),
            JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
    }
}
