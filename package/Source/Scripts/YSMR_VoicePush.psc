Scriptname YSMR_VoicePush extends ActiveMagicEffect
Int Property PushForce Auto

Event OnEffectStart(Actor Target, Actor Caster)
  If !Target || !Caster
    Return
  EndIf
  Float force = PushForce as Float
  If Caster == Game.GetPlayer()
    ; A zero-soul three-word push should already throw farther than the stock force of 15.
    force += 5.0
    force *= 1.0 + 0.025 * Caster.GetActorValue("DragonSouls")
  EndIf
  Caster.PushActorAway(Target, force)
EndEvent
