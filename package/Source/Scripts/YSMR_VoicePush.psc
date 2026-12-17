Scriptname YSMR_VoicePush extends ActiveMagicEffect
Int Property PushForce Auto
Perk Property SoulPower Auto
GlobalVariable Property MiraakStolenSouls Auto

Event OnEffectStart(Actor Target, Actor Caster)
  If MiraakStolenSouls
    ; Only Miraak's innate ability binds this property. Its spell condition compares
    ; the base value, so the three reserve souls and other modifiers stay separate.
    If Target && Target != Game.GetPlayer()
      Target.SetActorValue("DragonSouls", MiraakStolenSouls.GetValue())
    EndIf
    Return
  EndIf
  If !Target || !Caster
    Return
  EndIf
  Float force = PushForce as Float
  Bool isPlayer = Caster == Game.GetPlayer()
  If isPlayer
    ; A zero-soul three-word push should already throw farther than the stock force of 15.
    force += 5.0
  EndIf
  If isPlayer || (SoulPower && Caster.HasPerk(SoulPower))
    force *= 1.0 + 0.025 * Caster.GetActorValue("DragonSouls")
  EndIf
  Caster.PushActorAway(Target, force)
EndEvent
