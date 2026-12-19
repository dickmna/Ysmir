Ysmir - Shout System Overhaul 2.0.0

Installation

Install the archive with Vortex or Mod Organizer 2. When upgrading, replace the previous Ysmir installation. Let any active shouts and summons expire first. Enable Ysmir - Shout System Overhaul.esp. Its masters are Skyrim.esm, Update.esm, Dawnguard.esm and Dragonborn.esm.

When the Unofficial Skyrim Special Edition Patch (USSEP) is active, the installer automatically adds Ysmir - USSEP Patch.esp. Enable this ESL-flagged patch after USSEP and Ysmir to keep the three Sovngarde heroes' pickpocket protection. If you switch USSEP on or off later, reinstall Ysmir using the replace option to refresh the patch.

Select Immersive Illusion Spells in the installer if you use that mod and its Throw Voice add-on. Enable GTS Spells Addon.esp and GTS Spells Throw Voice Tweak.esp. Load Ysmir - Immersive Illusion Spells Patch.esp after both of them and Ysmir. The installer includes patch 1.2.2 for Immersive Illusion Spells 1.3.1. If you used the separate three-way model patch for Forceful Tongue and Immersive Illusion Spells, disable it with this setup.

Fragments of Akatosh 1.0.2 separates its own dragon and player words. Disable the old Ysmir - Fragments of Akatosh Patch.esp when upgrading to that version. Ysmir includes the player speed correction from Slow Time Edit and the mechanics of Kotoy's 300-damage Overpowered Soul Tear. If you installed Slow Time Edit.esp, disable it or load it before Ysmir. Disable Soul Tear Area Of Effect Vanilla Damage.esp to use Ysmir's Dawnguard visuals.

Five gameplay options

Choose any combination. All five start checked. Reinstall with Replace to change them. This clears obsolete copies of loose scripts. Changing options does not undo a word you unlocked or a gift you bought.

5-Second Base Cooldown at Every Word Level
All 27 shouts use their original words and rank spells. Every rank has a five-second base cooldown, modified by ShoutRecoveryMult. Turning this off restores the official recovery times and Dragon Aspect's once-a-day limit. Ysmir then leaves the player's recovery timer alone.

Dragon Souls Empower Your Voice
Each unspent dragon soul adds 2.5% to eligible magnitudes and durations. At 40 souls the multiplier is 2. Eligible spells from other mods can also scale through MagicShout. Range, base dash distance, world time scale, hero levels and Dragon Aspect's cooldown reduction stay fixed. Miraak starts with three souls for shout scaling (+7.5%). Each additional soul he keeps adds 2.5%. Reclaiming a stolen soul reduces his bonus accordingly.

Turning this off also disables the extra push force, attack speed, summon duration and summon counts from held souls. Fire Breath still summons two Fire Wyrms on a qualifying kill and Dragon Aspect summons one Ancient Dragonborn on a qualifying hit. The shout descriptions below assume this option is enabled.

Read a Word Wall and Use Its Word
Reading a wall teaches and unlocks its word. Leave this unchecked to use the usual soul cost or your own word wall scripts.

Heal upon Absorbing a Dragon Soul
Absorbing a soul from a slain dragon fully restores Health, Magicka and Stamina.

Exchange Dragon Souls at the Summit of Apocrypha
After defeating Miraak, open Waking Dreams at the summit to reveal the constellations. Look for the two dragons facing each other on the inner arc, closer to the book than the skill resets. Activate Dragonborn, choose a gift and confirm. One soul buys one perk point or a permanent increase of 10 to maximum Health, Magicka or Stamina. Choose Exchange Again to continue. Only souls still held count for shout scaling. The central book takes you back to Solstheim as usual. The outer constellations refund perks as before.

If upgrading from 1.8.0, replace the installation so the old book script cannot remain. The exchange option supplies DLC2MiraakAltarActivator.pex. Its book activators keep the original forwarding behavior.

Shouts

The following values are for a player with no unspent dragon souls or other bonuses.

Aura Whisper shows friendly and hostile targets in different colors and detects undead, Daedra and Dwarven automatons. It uses the original exterior and interior ranges of 500 and 300. Duration is 10, 20 or 30 seconds.

Call of Valor summons the original Nord heroes for 60 seconds with their golden Sovngarde glow. All three heroes are level 100 and retain their eleven perks. Each hero uses the same class, skills and combat shouts in Call of Valor, Sovngarde and the Elder Scroll vision. Gormlaith knows Healing only in Sovngarde and Call of Valor. Felldir retains nine spells and the human version of Frost Breath. He no longer casts Lightning Storm, Blizzard, Fire Storm or Dragonhide. Hakon specializes in two-handed combat. Hakon uses Fire Breath and Dismay in place of Whirlwind Sprint and Elemental Fury so all three heroes have recorded lines for every shout they use. In all three appearances, including Sovngarde and the Elder Scroll vision, Felldir wears Greybeard robes and boots and carries no weapon. Gormlaith and Hakon wear Ancient Nord armor without helmets. Gormlaith carries a Nord Hero Sword, a steel shield, a Nord Hero Bow and 30 Nord Hero Arrows. Hakon carries a Nord Hero Battle Axe. Quest scenes still direct scripted shouts and actions. The living heroes in the vision have no Sovngarde glow.

Dismay retains the original stagger and its level limits of 7, 15 and 24 for 30 seconds. The player can also frighten hostile undead, Daedra, dragons and Dwarven automatons.

Elemental Fury uses Skyrim's temporary weapon enchantment and grants 30%, 50% or 70% attack speed for 15 seconds. Each hit rolls fire, frost and shock independently at 50% each. Each successful element deals 10, 20 or 30 base Health damage at the respective rank. Frost also drains twice that amount of Stamina, and shock drains half that amount of Magicka. The enchantment costs no charge. The original wind spirals carry the elements that triggered on the last hit. All seven combinations use the same artwork in first and third person. A hit with no elemental damage restores the plain wind effect.

Battle Fury uses Dragonborn's temporary weapon enchantment for the same speed bonuses. It affects eligible nonhostile melee combatants within 25 feet, including commanded actors, for 60, 120 or 180 seconds. Both shouts follow the original restrictions on enchanted weapons.

For both shouts, dragon souls scale the bonus to attack speed. With 40 unspent souls, the third word gives a 140% bonus, bringing normal attack speed to 2.40 times its original value. Elemental Fury then deals 60 base damage per triggered element.

Kyne's Peace can calm every type of target and retains its original animal detection and temporary faction behavior. Its base level limit is 20. The three ranks have areas of 75, 150 and 250 and last 60, 120 and 180 seconds.

Marked for Death retains the original Health damage of 1, 2 or 3 per second and armor reduction of 25, 50 or 75 for 60 seconds. It also reduces Magic Resistance by 25 for 10, 20 or 30 seconds.

Slow Time reduces world speed to 30%, 20% or 10% for 8, 12 or 16 seconds. The player's time multiplier stays at 1. Dragon souls extend the duration.

Storm Call acquires targets within 600 units. A dedicated mesh makes the bolt visible when looking straight at the target. Lightning falls from the original emission positions. Random strikes on scenery leave a brief electrical flash with no damage or knockback. Direct strikes keep their original impact and deal 40, 60 or 80 Health damage and half as much Magicka damage. The storm lasts 60, 120 or 180 seconds.

All three words of Throw Voice use the original impact wave and distraction voice at the aimed surface. The optional patch uses Immersive Illusion Spells' invisible projectile to carry blindness to nearby targets on the second and third words. Their base magnitudes are 40 and 80, with an area of 250 and durations of 15 and 30 seconds.

Unrelenting Force retains the original stagger on the first two words. The player's three-word push has a base force of 20 and scales with dragon souls. The original knockback-immunity and Black Book effects still apply.

Whirlwind Sprint retains all three original dashes. A nine-foot cloak pushes nearby hostile targets away from the caster for one second with a fixed force of 10 and zero extra damage.

Drain Vitality absorbs Stamina at rank one, adds Magicka at rank two and Health at rank three. Each drains 5 points per second for 30 seconds and returns them to the caster. The original stagger remains. Dragons using the same effects absorb at their original magnitudes and durations.

Soul Tear uses the 300-damage version of Overpowered Soul Tear with Dawnguard visuals. The first two ranks use their original projectiles and a stagger magnitude of 0.5. The third pierces targets, deals 300 damage and traps souls for two seconds. Its reanimation spell raises targets up to level 99 for 60 seconds and carries a perk granting 100 extra command slots.

Dragon Aspect retains its armor, power attacks and shout bonus. Destruction and Restoration spells gain 25% magnitude from the first word. From the second word, Fire, Frost and Magic Resistance each increase by 25 points at base. While the third word is active, taking a hit at 50% health or less summons one level-100 Ancient Dragonborn for 20 seconds. You summon one more for every five unspent dragon souls, up to five at 20 souls. This costs no souls. After 30 seconds, another hit at 50% health or less can trigger the summon again. The shout cooldown reduction stays at 20%.

Fire Breath and Frost Breath leave a wall of their element wherever that rank originally left a fire or frost hazard. The walls use Skyrim's wall effects and last 30 seconds. Their base contact damage is 20 and gains 2.5% per unspent dragon soul. Frost walls carry the original five-second slow in the same contact spell, so its magnitude also benefits from the soul bonus.

Ice Form freezes targets for 15, 30 or 60 seconds at base. With the Dragonborn Frost Black Book reward, each rank of Frost Breath can also freeze targets for a base 15 seconds. Follow-up spells, shouts and weapon hits use the frozen target's normal defenses.

The other nine shouts follow their original gameplay with dragon soul scaling. Durnehviir's quest controls his arrival, word teaching and departure. His stay lasts one in-game hour times the soul multiplier.

Meditation and summons

Paarthurnax can teach you all three meditations. Learn Fus, Feim and Yol individually in any order. Learning a new word keeps the other two benefits. If a previous version removed an ability, ask him to teach it again.

With Dragonborn Flame, a target dying under your direct Fire Breath effect spawns two Fire Wyrms, plus one per five unspent dragon souls, up to eight at 30 souls. The fire wall alone does not trigger this reward. Wyrms can roam and are less aggressive toward neutral actors. They no longer have Frost Breath or Ice Storm. Their level, attack damage, fire resistance, weakness to frost and waterwalking are unchanged. Neither summon spends souls.

This version supplies DLC2VoiceFireBreathScript.pex and FreeformHighHrothgarBScript.pex. If another mod replaces either script, only the winning copy runs. Check script conflicts when upgrading.

Presentation

Player shouts use their original English voice pitch. Two- and three-word releases add echo. Storm Call, Clear Skies, Unrelenting Force and Marked for Death use Skyrim's original release sounds at every rank. Elemental Fury uses Skyrim's original thunder on hit. The inventory includes the corrected white, pink and frost models. Throw Voice keeps its striped texture on the corrected front wave.

Recovering an old save's shout cooldown

The older external bat ultimatedragonborn can force ShoutRecoveryMult to zero. To restore the normal base multiplier after using that version, remove cooldown-reducing equipment, let cooldown modifiers expire and enter the following commands. The second should return 1.00. Save to a new slot.

player.forceav ShoutRecoveryMult 1
player.getav ShoutRecoveryMult
