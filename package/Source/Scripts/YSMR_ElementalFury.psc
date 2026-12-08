Scriptname YSMR_ElementalFury extends ActiveMagicEffect
; The former swing/burst properties remain only for already-running 1.4.15 effects.
; All functions used here are vanilla Papyrus. No modified animation is needed.
Spell Property Fire Auto
Spell Property Frost Auto
Spell Property Shock Auto
Spell Property Signal Auto
FormList Property Signals Auto
FormList Property ArtByMask Auto
FormList handArt
Bool drawn
Bool refreshing
Bool dirty
Bool reloadArt
Bool finished
FormList Property CurvedWeapons Auto
Keyword Property Warhammer Auto
VisualEffect rightFX
VisualEffect leftFX
Actor bearer
Bool running
Float fireReady
Float frostReady
Float shockReady
Float lastClock

Event OnEffectStart(Actor akTarget, Actor akCaster)
  If Signal
    If akCaster
      Signal.Cast(akCaster, akCaster)
    EndIf
    Return
  EndIf
  bearer = akTarget
  If Signals
    handArt = ArtByMask.GetAt(0) as FormList
    drawn = bearer.IsWeaponDrawn()
    RegisterForAnimationEvent(bearer, "weaponDraw")
    RegisterForAnimationEvent(bearer, "weaponSheathe")
    UpdateHands()
    Return
  EndIf
  running = True
  RegisterForAnimationEvent(bearer, "HitFrame")
EndEvent

Event OnAnimationEvent(ObjectReference akSource, String asEventName)
  If Signals && !finished && akSource == bearer
    drawn = asEventName == "weaponDraw"
    UpdateHands()
    Return
  EndIf
  If !running || akSource != bearer || asEventName != "HitFrame"
    Return
  EndIf
  Float now = Utility.GetCurrentRealTime()
  ; Real-time timestamps reset when the game executable restarts.
  If now < lastClock
    fireReady = 0.0
    frostReady = 0.0
    shockReady = 0.0
  EndIf
  lastClock = now
  If now >= fireReady && Utility.RandomInt(1, 100) <= 50
    fireReady = now + 2.0
    Fire.Cast(bearer, bearer)
  EndIf
  If running && now >= frostReady && Utility.RandomInt(1, 100) <= 50
    frostReady = now + 2.0
    Frost.Cast(bearer, bearer)
  EndIf
  If running && now >= shockReady && Utility.RandomInt(1, 100) <= 50
    shockReady = now + 2.0
    Shock.Cast(bearer, bearer)
  EndIf
EndEvent

Event OnEffectFinish(Actor akTarget, Actor akCaster)
  If Signals
    finished = True
    UnregisterForAnimationEvent(akTarget, "weaponDraw")
    UnregisterForAnimationEvent(akTarget, "weaponSheathe")
    drawn = False
    UpdateHands()
  ElseIf running
    running = False
    UnregisterForAnimationEvent(akTarget, "HitFrame")
  EndIf
EndEvent

Event OnMagicEffectApply(ObjectReference akCaster, MagicEffect akEffect)
  If !Signals || finished || !bearer || akCaster != bearer || !Signals.HasForm(akEffect)
    Return
  EndIf
  Int mask = 0
  While mask < 8
    If Signals.GetAt(mask) == akEffect
      FormList selected = ArtByMask.GetAt(mask) as FormList
      If selected != handArt
        handArt = selected
        UpdateHands()
      EndIf
      Return
    EndIf
    mask += 1
  EndWhile
EndEvent

VisualEffect Function HandEffect(Bool left)
  Weapon blade = bearer.GetEquippedWeapon(left)
  If !blade
    Return None
  EndIf
  Int hand = 1
  Int side = 0
  If left
    hand = 0
    side = 1
  EndIf
  Int kind = bearer.GetEquippedItemType(hand)
  If kind < 1 || kind > 6 || (left && kind >= 5)
    Return None
  EndIf
  If kind == 1 && CurvedWeapons.HasForm(blade)
    kind = 8
  ElseIf kind == 6 && blade.HasKeyword(Warhammer)
    kind = 7
  EndIf
  Return HandArt.GetAt((kind - 1) * 2 + side) as VisualEffect
EndFunction

Function UpdateHands()
  dirty = True
  If refreshing
    Return
  EndIf
  refreshing = True
  While dirty
    dirty = False
    If reloadArt || finished || !drawn
      reloadArt = False
      ClearHands()
    EndIf
    If !finished && drawn && bearer
      PlayHands()
    EndIf
  EndWhile
  refreshing = False
  If finished
    bearer = None
  EndIf
EndFunction

Function PlayHands()
  VisualEffect nextRight = HandEffect(False)
  VisualEffect nextLeft = HandEffect(True)
  If rightFX != nextRight
    If rightFX
      rightFX.Stop(bearer)
    EndIf
    rightFX = nextRight
    If rightFX
      rightFX.Play(bearer, -1.0, None)
    EndIf
  EndIf
  If leftFX != nextLeft
    If leftFX
      leftFX.Stop(bearer)
    EndIf
    leftFX = nextLeft
    If leftFX
      leftFX.Play(bearer, -1.0, None)
    EndIf
  EndIf
EndFunction

Function ClearHands()
  If rightFX && bearer
    rightFX.Stop(bearer)
  EndIf
  If leftFX && bearer
    leftFX.Stop(bearer)
  EndIf
  rightFX = None
  leftFX = None
EndFunction

Event OnLoad()
  If Signals && bearer && !finished
    reloadArt = True
    drawn = bearer.IsWeaponDrawn()
    RegisterForAnimationEvent(bearer, "weaponDraw")
    RegisterForAnimationEvent(bearer, "weaponSheathe")
    UpdateHands()
  EndIf
EndEvent

Event OnObjectEquipped(Form akBaseObject, ObjectReference akReference)
  If Signals && bearer && !finished && (akBaseObject as Weapon)
    UpdateHands()
  EndIf
EndEvent

Event OnObjectUnequipped(Form akBaseObject, ObjectReference akReference)
  If Signals && bearer && !finished && (akBaseObject as Weapon)
    UpdateHands()
  EndIf
EndEvent
