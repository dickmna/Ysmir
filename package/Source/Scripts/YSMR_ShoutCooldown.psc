Scriptname YSMR_ShoutCooldown extends ReferenceAlias
Form durnehviirShout
Form durnehviirSpell
DLC1VQDragonScript durnehviirQuest
Bool legacySprintEventsCleared
GlobalVariable dragonsAbsorbed
Int lastAbsorbed
Bool fiveSeconds
Bool soulScaling
Bool soulHealing

; Re-read the selected ESP on every load. Constant globals never store the choice in a save.
Bool Function OptionEnabled(Int localID)
    GlobalVariable option = Game.GetFormFromFile(localID, "Ysmir - Shout System Overhaul.esp") as GlobalVariable
    Return option && option.GetValueInt() == 1
EndFunction

Event OnInit()
    BindDragonAbsorption()
    RemoveNPCShouts()
    BindDurnehviir()
    legacySprintEventsCleared = True
EndEvent

Event OnPlayerLoadGame()
    BindDragonAbsorption()
    RemoveNPCShouts()
    BindDurnehviir()
    ; Retire the registrations held by the 1.4.2/1.4.3 player alias on existing saves.
    If !legacySprintEventsCleared
        Actor player = GetActorReference()
        UnregisterForUpdate()
        UnregisterForAnimationEvent(player, "shoutStart")
        UnregisterForAnimationEvent(player, "shoutRelease")
        UnregisterForAnimationEvent(player, "shoutStop")
        UnregisterForAnimationEvent(player, "ShoutSprintShortStart")
        UnregisterForAnimationEvent(player, "ShoutSprintMediumStart")
        UnregisterForAnimationEvent(player, "ShoutSprintLongStart")
        UnregisterForAnimationEvent(player, "ShoutSprintLongestStart")
        legacySprintEventsCleared = True
    EndIf
EndEvent

; MQKillDragon increments this counter immediately before granting the player a soul.
; Snapshot it on install and load so existing souls never trigger a heal.
Function BindDragonAbsorption()
    fiveSeconds = OptionEnabled(0x9FA)
    soulScaling = OptionEnabled(0x9FB)
    soulHealing = OptionEnabled(0x9FC)
    If !soulHealing
        UnregisterForTrackedStatsEvent()
        dragonsAbsorbed = None
        Return
    EndIf
    dragonsAbsorbed = Game.GetFormFromFile(0x01C0F2, "Skyrim.esm") as GlobalVariable
    If dragonsAbsorbed
        lastAbsorbed = dragonsAbsorbed.GetValueInt()
        RegisterForTrackedStatsEvent()
    EndIf
EndFunction

Event OnTrackedStatsEvent(String arStatName, Int aiStatValue)
    If !soulHealing || arStatName != "Dragon Souls Collected" || !dragonsAbsorbed
        Return
    EndIf
    Int count = dragonsAbsorbed.GetValueInt()
    If count <= lastAbsorbed
        Return
    EndIf
    lastAbsorbed = count
    Actor player = GetActorReference()
    If player && !player.IsDead()
        RestorePool(player, "Health")
        RestorePool(player, "Magicka")
        RestorePool(player, "Stamina")
    EndIf
EndEvent

Function RestorePool(Actor player, String pool)
    Float missing = player.GetActorValueMax(pool) - player.GetActorValue(pool)
    If missing > 0.0
        player.RestoreActorValue(pool, missing)
    EndIf
EndFunction

Function RemoveNPCShouts()
    ; Each provider owns its list, so optional patches never overwrite one another.
    RemoveShoutPairs(Game.GetFormFromFile(0x87B, "Ysmir - Shout System Overhaul.esp") as FormList)
    RemoveShoutPairs(Game.GetFormFromFile(0x803, "C0DA - Truth in Legends Boss Shouts.esp") as FormList)
EndFunction

Function RemoveShoutPairs(FormList replacements)
    Actor player = GetActorReference()
    If !player || !replacements
        Return
    EndIf
    Int index = 0
    While index + 1 < replacements.GetSize()
        Shout npcVoice = replacements.GetAt(index) as Shout
        Shout playerVoice = replacements.GetAt(index + 1) as Shout
        If npcVoice && playerVoice && npcVoice != playerVoice
            Bool equipped = player.GetEquippedShout() == npcVoice
            If player.RemoveShout(npcVoice) && equipped && player.HasSpell(playerVoice)
                player.EquipShout(playerVoice)
            EndIf
        EndIf
        index += 2
    EndWhile
EndFunction

Event OnSpellCast(Form akSpell)
    If fiveSeconds && (akSpell as Shout)
        Actor player = GetActorReference()
        player.SetVoiceRecoveryTime(5.0 * player.GetActorValue("ShoutRecoveryMult"))
    EndIf
    If durnehviirQuest && (akSpell == durnehviirShout || akSpell == durnehviirSpell)
        ; EndSummonWait starts the original timer after a successful landing and word scene.
        If soulScaling
            durnehviirQuest.fSummonTime = 1.0 + 0.025 * GetActorReference().GetActorValue("DragonSouls")
        Else
            durnehviirQuest.fSummonTime = 1.0
        EndIf
    EndIf
EndEvent

Function BindDurnehviir()
    durnehviirShout = Game.GetFormFromFile(0x30D2, "Dawnguard.esm")
    durnehviirSpell = Game.GetFormFromFile(0x30D5, "Dawnguard.esm")
    durnehviirQuest = Game.GetFormFromFile(0xC73A, "Dawnguard.esm") as DLC1VQDragonScript
EndFunction
