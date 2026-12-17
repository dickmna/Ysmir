Scriptname DLC2VoiceFireBreathScript extends ActiveMagicEffect

; Keep the vanilla property and saved variable layout. The direct breath owns the kill window.
GlobalVariable Property DLC2BlackBookReward3 Auto
ActorBase Property Wyrm Auto
Bool AllGood
Actor SpellTarget

Event OnEffectStart(Actor akTarget, Actor akCaster)
    If akCaster == Game.GetPlayer() && DLC2BlackBookReward3.GetValue() == 2.0
        SpellTarget = akTarget
        AllGood = True
    EndIf
EndEvent

Event OnDying(Actor akKiller)
    If !AllGood || !SpellTarget || !Wyrm
        Return
    EndIf
    AllGood = False
    ; Dragon Storm starts with two and unlocks six further slots at 5..30 held souls.
    Float souls = Game.GetPlayer().GetActorValue("DragonSouls")
    Int remaining = 2
    Int threshold = 5
    While threshold <= 30 && souls >= threshold
        remaining += 1
        threshold += 5
    EndWhile
    While remaining > 0
        SpellTarget.PlaceActorAtMe(Wyrm, 4, None)
        remaining -= 1
    EndWhile
EndEvent
