# Changelog

## 2.0.0

- Set the three Nord heroes to level 100 in Call of Valor, Sovngarde and the Elder Scroll vision. Ancient Dragonborn summons remain level 100.
- Removed Lightning Storm, Blizzard, Fire Storm and Dragonhide from Felldir in all three appearances. He retains nine spells and seven shouts. The USSEP patch carries the same changes.

- Based on the 1.7.1 release. Move the 1.8.0 soul exchange to a separate twin-dragon outline inside the skill ring at the Summit of Apocrypha. One soul buys a perk point or 10 permanent Health, Magicka or Stamina.
- The installer offers independent choices for recovery, scaling, word walls, healing and the exchange. Throw Voice follows the selected recovery option.

## 1.7.1 — 2026-12-17

- With all three words of Dragon Aspect active, taking a hit at 50% health or less summons Ancient Dragonborn. Another qualifying hit can trigger the effect after 30 seconds. Each summon still lasts 20 seconds and brings one to five level-100 allies based on unspent dragon souls.

## 1.7.0 — 2026-12-17

- Learn all three meditations from Paarthurnax separately and keep the benefits together.
- Dragonborn Flame summons 2–8 Fire Wyrms per qualifying death. Wyrms can wander, are less aggressive and no longer have the two frost shouts. Their original stats are unchanged. Dragon Aspect summons 1–5 Ancient Dragonborn in combat at the third word. Both counts increase every five unspent dragon souls.
- Protected Call of Valor and Summon Durnehviir against spell absorption. Removed the unconfigured Become Ethereal visual script. Corrected Fire Breath flags and the third Frost Breath effect's skill association.
- Removed stray Cyclone sounds and limited the weapon wind loop to drawn weapons with an active speed effect. Restored the shout keyword on Cyclone and Battle Fury delivery effects without broadening dispels.

## 1.6.2 — 2026-12-17

- Removed Healing from Gormlaith in the Elder Scroll vision. She still knows it in Sovngarde and Call of Valor.

## 1.6.1 — 2026-12-17

- The heroes in Sovngarde and the Elder Scroll vision now match their Call of Valor counterparts in class, skills, spells and combat shouts. Felldir uses the same mage combat style and thirteen spells in both story appearances.
- The USSEP patch forwards the same changes. Quest scenes still direct scripted actions and shouts. The heroes in the vision retain their living appearance.

## 1.6.0 — 2026-12-17

- The three heroes use their Forceful Tongue equipment in Call of Valor, Sovngarde and the Elder Scroll vision. Felldir carries no weapon. Gormlaith and Hakon wear Ancient Nord armor without helmets. Gormlaith has a Nord Hero Sword and Bow, 30 Nord Hero Arrows and a steel shield. Hakon has a Nord Hero Battle Axe.
- Each summon has its own inventory. The vision still inherits equipment from Sovngarde. The USSEP patch forwards the same gear and retains the original pickpocket protection.

## 1.5.5 — 2026-12-17

- Call of Valor summons use Forceful Tongue's classes, skills and spells while retaining level 150, eleven perks each and their golden Sovngarde glow. Felldir uses the human Frost Breath. Hakon uses Fire Breath and Dismay in place of two shouts without recordings in his voice.
- Their equipment, Sovngarde and Elder Scroll scenes are unchanged.

## 1.5.4 — 2026-12-16

- Absorbing a soul from a slain dragon fully restores Health, Magicka and Stamina. The existing player alias listens for the game's soul statistic and checks the dragon absorption counter.
- Each held soul grants 2.5% to eligible effects, including Fury speed bonuses, Unrelenting Force knockback and Durnehviir's stay. Miraak's three starting souls grant 7.5%.

## 1.5.3 — 2026-12-13

- All three ranks of Elemental Fury use Skyrim's original Thunder B recording and mix on hit. Haknir's buff uses the same effect. The activation sound and looping wind are unchanged.

## 1.5.2 — 2026-12-13

- Call of Valor now gives each summoned hero the golden Sovngarde glow used by Forceful Tongue. All three ranks retain its golden arrival effect and Ysmir's 60-second base summon time.
- Each held dragon soul now grants 5% to eligible effects, including both Fury speed bonuses, Unrelenting Force knockback and Durnehviir's stay. Miraak's three starting souls grant 15%.

## 1.5.1 — 2026-12-13

- Each Elemental Fury rank now carries its release sound, screen effect and the 1.4.15 self burst on the first effect. The shared speed effect retains the single OnHit thunder.
- Restored the original enchantment shader that supplies the looping wind sound. The hand models and all seven elemental combinations are unchanged.

## 1.5.0 — 2026-12-13

- Elemental Fury now uses Skyrim's original wind radius, particle speed, size, lifetime and emission timing for all seven elemental looks. The wide opening gust subsides while the inner wind keeps spiralling around the weapon.
- Each dual-element combination has a dedicated texture that keeps both elements visible in the sustained spiral. First and third person share the same effects.

## 1.4.29 — 2026-12-13

- Rebuilt from 1.4.15. Elemental Fury and Battle Fury now use temporary weapon enchantments based on the original effects. Dragon souls scale the attack speed bonus. Elemental Fury rolls fire, frost and shock on each hit at zero charge cost.
- Elemental Fury shows the rolled elements in two wind spirals that share the same model across both camera views. The seven combinations use V.A.E.R. artwork. Plain wind returns when no element triggers.
- Drain Vitality uses the Dawnguard effects to transfer the drained attributes to the caster. Miraak's eligible shouts scale with his retained dragon souls.
- Storm Call's random bolts leave brief arcs on scenery. This flash has no damage or force. Direct hits keep their 1.4.15 effects and use the same dedicated lightning mesh.

## 1.4.19 — 2026-12-08

- Storm Call checks a 600-foot radius around its original outdoor cast point every 3–6 seconds. Later arrivals can be struck after the caster moves away. The original stray lightning continues to fall around the moving caster. The three ranks retain their weather, release thunder, sky lightning, dragon soul scaling and Companion's Insight damage rules.

## 1.4.18 — 2026-12-08

- Storm Call can strike newcomers throughout its duration, including non-hostile bystanders. The lightning carries MagicShout, so Companion's Insight handles follower damage under its original combat conditions. The one-second tracking effect has a fixed duration and the lightning delivers the hit.

## 1.4.17 — 2026-12-08

- Fixed Storm Call failing to strike enemies that enter its range. All three ranks keep the target effect active between cloak updates so the original lightning timer can fire.

## 1.4.16 — 2026-12-08

- Elemental Fury and Battle Fury use their original temporary weapon enchantments. Elemental Fury rolls Dragonborn Chaos Damage on weapon contact. Its MagicShout effects scale with held dragon souls. Weapons display jg1’s matching single, dual or triple-element art, and the original wind on a zero-element hit.
- Drain Vitality changes the three shared Dawnguard effects to Absorb, including the six dragon spells. The original effect IDs are available to Bards College Expansion.
- Storm Call uses a moving native cloak to acquire nearby living hostiles outdoors. Bethesda’s strike script retains the original lightning timing, projectiles and attribution.

## 1.4.15 — 2026-12-04

- Elemental Fury's shock burst now drains Magicka equal to half its Health damage. Its three ranks deal 5, 10 or 15 base Magicka damage, with the usual dragon soul scaling.

## 1.4.14 — 2026-12-04

- Elemental Fury's frost bursts now damage Stamina and its shock bursts damage Magicka by the same amount as Health. All three ranks use the same dragon soul scaling for both values.
- The installer always installs the same main plugin. When USSEP is active, it also installs an ESL-flagged patch for the three Sovngarde heroes. The patch combines USSEP's pickpocket protection with Ysmir's levels and perks.

## 1.4.13 — 2026-12-04

- Dragon Aspect now grants its listed frost resistance at the second and third words. Both main plugins give frost the same weight as fire, matching the USSEP fix.

## 1.4.12 — 2026-12-04

- Fixed Battle Fury's actual ally buff to use the chosen rank for both speed and duration, including eligible commanded actors and wielders of enchanted melee weapons.
- Elemental Fury and Battle Fury apply the attack-speed bonus to both hands. Each unspent soul adds 2.5% of that rank's 30%, 50% or 70% bonus. With 40 souls, the third word reaches 2.40 times normal attack speed.
- Elemental Fury uses the 10, 20 and 30 damage tiers of Dragonborn's Chaos Damage enchantments for each element. Fire already used these values. Frost and shock gain 5 base points at each rank. Soul growth applies to damage, with the same attack animation, burst visuals and independent two-second cooldowns.
- The four word-wall scripts now update their counters through native global-variable accessors and preserve the USSEP quest flow. Existing saves retain their form identifiers and script names.

## 1.4.10 — 2026-11-29

- Removed the 99 Magic Resistance and 500 armor that Ice Form and Dragonborn Frost granted to frozen targets. Follow-up damage uses the target's usual defenses.

## 1.4.9 — 2026-11-29

- Fire Breath and Frost Breath now leave 30-second fire or frost walls at their original hazard impacts. The dedicated wall damage effects carry MagicShout and scale with unspent dragon souls.

## 1.4.8 — 2026-11-27

- Restored Skyrim's release thunder for Clear Skies and Marked for Death at all three ranks. Marked for Death plays the thunder once through its Health damage effect.

## 1.4.7 — 2026-11-27

- Storm Call uses a dedicated mesh that improves the visibility of the descending bolt when looking straight at the target. It uses Skyrim's original impact.

## 1.4.6 — 2026-11-27

- Removed the console batch for learning every Word of Power. Word walls still teach and unlock words.
- Throw Voice uses Skyrim's impact wave and distraction voice at all three ranks. The Immersive Illusion Spells option retains its radial blindness, target conditions and soul scaling on the second and third words.
- Each of the three Nord heroes now shares level-150 stats and their eleven Forceful Tongue perks across Sovngarde, the Elder Scroll vision and Call of Valor. The English installer automatically forwards USSEP's Sovngarde hero fixes when USSEP is active.

## 1.4.5 — 2026-11-26

- Rebuilt the ten player shout voice sets from the original English performances. Second- and third-word release lines add echo at the original pitch. Single-word lines and openings use the original recordings.
- Restored the vanilla burst for both Storm Call release layers at all three ranks.
- On load, Ysmir also clears previously learned boss shouts listed by the optional Truth in Legends patch in the patch center.
- The combined playtest package includes Immersive Illusion Spells compatibility and the 81-word batch. Fragments of Akatosh 1.0.2 incorporates its own word fix.

## 1.4.4 — 2026-11-26

- Whirlwind Sprint applies a one-second, nine-foot cloak on each original dash. Hostile targets receive Shield Charge's force-10 push through the same projectile-free delivery used by Karstaag. The previous path tracker and per-target polling have been removed.
- Integrated the three shared Community Shaders shout menu models. Throw Voice uses the corrected front wave with its original striped material. The Immersive Illusion Spells patch 1.2.1 selects this model while retaining its second- and third-word blindness.

## 1.4.3 — 2026-11-26

- Storm Call uses Skyrim's emitter positions, lightning projectile and impact, with 600 acquisition. Its private copy of the damage effect adds the MagicShout keyword.
- Integrates Kotoy's 300-damage Overpowered Soul Tear records, including the cone, death listener, native reanimation and +100 perk. Projectile, impact and reanimation visuals come from Dawnguard.
- Whirlwind Sprint samples the end of the native dash after the voice animation stops and gives nearby enemies time to consume the final path segment.

## 1.4.2 — 2026-11-26

- Gives the player 100 additional commanded-actor slots when Dawnguard's Soul Tear spell raises a corpse.
- Whirlwind Sprint tracks positions from shout wind-up through the native dash. Contact with each hostile actor uses the caster's recorded path and the two actors' dimensions.
- Storm Call's original impact sound explosion now also displays a world-aligned bolt at the strike point. Each rank uses its existing damage event.

## 1.4.1 — 2026-11-26

- Restores official armor stacking for Marked for Death and the original stagger and target eligibility for Dismay. Player fear also reaches hostile members of the previously excluded species.
- Uses the vanilla exterior and interior ranges for both Aura Whisper colors. Summoned Heroes of Sovngarde inherit level 150 from their private templates and carry their own FT perks once.
- Applies Whirlwind Sprint’s one-second collision cloak directly alongside each native dash. Drops six identical Skyrim overrides.

## 1.4.0 — 2026-11-26

- Rebuilds player shouts from the winning official spells. Applies the fourteen selected enhancements, keeps the original DLC death and resurrection chain, and restores native Throw Voice placement.
- Retains the five-second baseline, word-wall unlocks, soul scaling and 1.3.3 audiovisual assets. Scales Durnehviir through its original game-time timer and Battle Fury on the actual recipient.
- Ports the temporary player clock from Slow Time Edit, keeps the original lightning damage ratio, and restores Dragon Aspect’s native defenses alongside its level-100 combat summon.
- Updates the Immersive Illusion Spells patch to 1.2.0. Only its three-word shout record needs an override.

## 1.3.3 — 2026-11-25

- Restores Dawnguard's lethal hit sequence, Health-based death listener, ash-effect link and secondary reanimation spell for Soul Tear. Keeps projectile penetration and the additional commanded-actor allowance.
- Expands the bounds of Storm Call's private lightning beam and mesh. Slow Time applies its player-speed perk before casting the world effect. Dragon Aspect keeps its 20% recovery reduction at every soul count.
- Gives every Throw Voice rank a visible aimed missile and the original impact and noise marker. Whirlwind Sprint knocks hostile actors away with a fixed force of 10.
- Adds an optional Fragments of Akatosh patch for dragon shouts sharing player words and updates the Immersive Illusion Spells patch to carry its blindness on the new projectile.

## 1.3.2 — 2026-11-25

- Fire Breath displays Skyrim's original inventory model. Its shout and all three ranks use the game's `MAGINVShoutFire` static. The Forceful Tongue mesh has been removed from the package.

## 1.3.1 — 2026-11-25

- Unrelenting Force uses Skyrim's original release recordings for one, two and three words and its original flying push wave. Clear Skies and Storm Call retain their Storm Voice thunder. The Thundering Shouts player recordings carry the same echoes as 1.3.0.

## 1.3.0 — 2026-11-25

- Restores the release cues on all three ranks of Clear Skies and Elemental Fury and on the Battle Fury weapon enchantment.
- Loads Thundering Shouts player dialogue from Ysmir's own voice archive. Fire Breath uses the original release, flight and cast-loop recordings. Frost Breath uses Airgetlam for its release and the original flight recording.
- The other 25 player shouts use Storm Voice release effects. Dragon Aspect uses its three dedicated recordings, Animal Allegiance gains its named release, and Cyclone draws from three Storm Voice whirlwind takes. All sound bindings are native. The runtime retains four official masters and twelve scripts.

## 1.2.5 — 2026-11-16

- Removes all five Miraak-specific shout cooldown overrides, restoring inheritance from the official game records. Player and Nord hero five-second recovery remains intact.
- Keeps the existing native player cast listener, including third-party Shout support and native recovery modifiers. No scripts, FormIDs or dependencies added.
- Rewrites the English Nexus description from the user's Chinese revision and reconciles the wording with the current runtime behavior.

## 1.2.4 — 2026-11-16

- Adds one short native OnSpellCast listener to the existing player alias. Normal player shouts, including third-party Shout forms, set the current recovery timer to five seconds times the current ShoutRecoveryMult, preserving native cooldown reductions.
- No polling, waits, new quests, alias IDs, FormIDs, SKSE or additional mod masters. Twelve runtime scripts; all previous scripts and gameplay records remain unchanged except the controller quest's new VMAD binding.
- Cooldown compatibility does not depend on MagicShout. Soul growth remains the same native keyword-based magnitude/duration perk at 2.5% per held soul; script constants, area and NPC levels do not automatically scale.
- External shout menu records and NPC cooldowns are not rewritten. Script-managed cooldowns and old-save event attachment require in-game testing; published validation is offline only.

## 1.2.3 — 2026-11-16

- Keeps all nine Nord hero variants at fixed level 150 and removes their extra Health, Magicka and Stamina offsets. Their native race/class auto-calculation, gear, perks and spell lists remain intact; player souls affect summon duration, not hero level.
- Keeps every hero shout at 5/5/5 seconds and adds only five necessary Miraak shout overrides. Preserves official spell/word links and quest behavior; other Miraak/Greybeard variants already have five-second cooldowns.
- Removes Animal Allegiance's Health/Stamina buffs and their two unused private effects. Released FormIDs stay reserved and are never reassigned.
- Built directly from 1.2.0; 2.5% soul progression, 11 runtime scripts and four official masters remain unchanged. No new runtime scripts or FormIDs.

## 1.2.0 — 2026-11-15

- Soul Tear uses a private native Cone projectile, preserving the original range, speed, zero spread, collision radius and visual fields.
- Adds 100 commanded-actor slots only for the actual Soul Tear reanimation spell, through the existing player perk and the Ritual Stone's native condition pattern.
- Migrates 276 inherited EditorIDs, one script property and retained resource paths to the Ysmir namespace; preserves every released FormID.
- Adds one projectile record. Runtime remains 11 scripts, no SKSE and no other mod masters.
- Replaces this repository's former SKSE implementation on the main branch with the native implementation. Earlier history and release tags remain available.

## 1.1.4

- Uses the original Dragonborn fire-wyrm script and removes its redundant custom counterpart; 11 runtime scripts.

## 1.1.3

- Restores the original Storm Call script. Native Companion's Insight handles the MagicShout-tagged private lightning damage effect.

## 1.1.2

- Uses Reduced Shaders for the Elemental Fury bursts.

## 1.1.1

- Isolates shared stagger and damage effects, protects shared vanilla inventory paths, and stabilizes released FormIDs.

## 1.1.0

- Establishes generic native MagicShout magnitude/duration growth, duration-only Slow Time progression and standalone shout changes.
