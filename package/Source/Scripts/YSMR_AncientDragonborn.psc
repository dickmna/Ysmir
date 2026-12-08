ScriptName YSMR_AncientDragonborn Extends ActiveMagicEffect

; This released spell relay also supports repeated casts from one fixed location.
Spell Property YSMR_DragonAspectSummon Auto
Spell Property StormArea Auto
Static Property XMarker Auto
GlobalVariable Property StormSwitch Auto
ObjectReference origin
Actor stormCaster

Event OnEffectStart(Actor akTarget, Actor akCaster)
  If !StormArea
    YSMR_DragonAspectSummon.Cast(akTarget, None)
    Return
  EndIf
  stormCaster = akCaster
  origin = akTarget.PlaceAtMe(XMarker)
  If origin
    StormSwitch.SetValue(1.0)
    RegisterForSingleUpdate(Utility.RandomFloat(3.0, 6.0))
  EndIf
EndEvent

Event OnUpdate()
  ObjectReference anchor = origin
  If !anchor || StormSwitch.GetValue() != 1.0
    Return
  EndIf
  Cell originCell = anchor.GetParentCell()
  If originCell && originCell.IsAttached()
    StormArea.RemoteCast(anchor, stormCaster, anchor)
  EndIf
  If anchor == origin
    RegisterForSingleUpdate(Utility.RandomFloat(3.0, 6.0))
  EndIf
EndEvent

Event OnEffectFinish(Actor akTarget, Actor akCaster)
  If !StormArea
    akTarget.DispelSpell(YSMR_DragonAspectSummon)
    Return
  EndIf
  ObjectReference anchor = origin
  origin = None
  If anchor
    anchor.Delete()
  EndIf
EndEvent
