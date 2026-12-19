ScriptName YSMR_AncientDragonborn Extends ActiveMagicEffect

Spell Property YSMR_DragonAspectSummon Auto
Bool coolingDown = False

; Match Dragonborn's hit threshold and delay without tying the summon to current health.
Event OnHit(ObjectReference akAggressor, Form akSource, Projectile akProjectile, Bool abPowerAttack, Bool abSneakAttack, Bool abBashAttack, Bool abHitBlocked)
  If coolingDown
    Return
  EndIf
  Actor akTarget = GetTargetActor()
  ; Recheck after the native calls so simultaneous hits cannot cast twice.
  If akTarget && akTarget == Game.GetPlayer() && akTarget.GetActorValuePercentage("Health") <= 0.5 && !coolingDown
    coolingDown = True
    YSMR_DragonAspectSummon.Cast(akTarget, None)
    Utility.Wait(30.0)
    coolingDown = False
  EndIf
EndEvent

Event OnEffectFinish(Actor akTarget, Actor akCaster)
  coolingDown = True
  akTarget.DispelSpell(YSMR_DragonAspectSummon)
EndEvent
