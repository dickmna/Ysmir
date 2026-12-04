ScriptName YSMR_BattleFury Extends ActiveMagicEffect
Spell Property DLC2VoiceElementalFury Auto
Spell Property SoulScaledBuff Auto
Actor Property PlayerRef Auto
Spell Property AllyBuff Auto

Event OnEffectStart(Actor akTarget, Actor akCaster)
  If AllyBuff
    If !akTarget || !akCaster || akTarget == akCaster || akTarget.IsDead()
      Return
    EndIf
    If akTarget.IsHostileToActor(akCaster) || akCaster.IsHostileToActor(akTarget)
      Return
    EndIf
    Int right = akTarget.GetEquippedItemType(1)
    Int left = akTarget.GetEquippedItemType(0)
    If (right >= 1 && right <= 6) || (left >= 1 && left <= 6)
      AllyBuff.Cast(akCaster, akTarget)
    EndIf
    Return
  EndIf

  ; Released effects in existing saves still carry the 1.4.10 properties.
  If akCaster == PlayerRef && SoulScaledBuff && akCaster.GetActorValue("DragonSouls") > 0.0
    SoulScaledBuff.Cast(akCaster, akTarget)
  ElseIf DLC2VoiceElementalFury
    DLC2VoiceElementalFury.Cast(akTarget, None)
  EndIf
EndEvent
