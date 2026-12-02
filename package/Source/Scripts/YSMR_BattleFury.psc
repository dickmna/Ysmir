ScriptName YSMR_BattleFury Extends ActiveMagicEffect
Spell Property DLC2VoiceElementalFury Auto
Spell Property SoulScaledBuff Auto
Actor Property PlayerRef Auto

Event OnEffectStart(Actor akTarget, Actor akCaster)
  If akCaster == PlayerRef && SoulScaledBuff && akCaster.GetActorValue("DragonSouls") > 0.0
    SoulScaledBuff.Cast(akCaster, akTarget)
  Else
    DLC2VoiceElementalFury.Cast(akTarget, None)
  EndIf
EndEvent
