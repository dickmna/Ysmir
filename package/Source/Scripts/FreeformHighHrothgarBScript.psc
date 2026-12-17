Scriptname FreeformHighHrothgarBScript extends Quest

; Preserve all six quest bindings and the three entry points used by the vanilla topic fragments.
MagicEffect Property GreybeardsAbFeim Auto
MagicEffect Property GreybeardsAbFus Auto
MagicEffect Property GreybeardsAbYol Auto
Spell Property GreybeardsFeimAbility Auto
Spell Property GreybeardsFusAbility Auto
Spell Property GreybeardsYolAbility Auto

Function GiveFusAbility()
    LearnMeditation(GreybeardsFusAbility)
EndFunction

Function GiveFeimAbility()
    LearnMeditation(GreybeardsFeimAbility)
EndFunction

Function GiveYolAbility()
    LearnMeditation(GreybeardsYolAbility)
EndFunction

Function LearnMeditation(Spell lesson)
    Actor student = Game.GetPlayer()
    ; Feim's active effect is conditional. The learned ability remains on the player.
    If lesson && !student.HasSpell(lesson)
        student.AddSpell(lesson, True)
    EndIf
EndFunction
