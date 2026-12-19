Scriptname DLC2MiraakAltarActivator extends ObjectReference

; Port of 1.8.0. Only the new constellation has this binding.
FormList Property YSMR_Pages Auto
Quest Property YSMR_Summit Auto
Spell Property YSMR_Reward Auto
Message Property YSMR_NoSouls Auto
Message Property YSMR_Combat Auto
Bool YSMR_InUse

Event OnInit()
    SetNoFavorAllowed(True)
EndEvent

Event OnActivate(ObjectReference akActivator)
    If !YSMR_Pages
        ; Original Dragonborn activators always forward directly to their book.
        GetLinkedRef(None).OnActivate(akActivator)
        Return
    EndIf
    If YSMR_InUse
        Return
    EndIf
    YSMR_InUse = True
    If akActivator == Game.GetPlayer() && YSMR_Pages.GetSize() == 7
        YSMR_Exchange(Game.GetPlayer())
    EndIf
    YSMR_InUse = False
EndEvent

Bool Function YSMR_CanSpend(Actor player)
    If !YSMR_Summit || !(YSMR_Summit.IsStageDone(590) || YSMR_Summit.IsCompleted())
        Return False
    EndIf
    If IsDisabled() || player.IsDead() || GetDistance(player) > 512.0
        Return False
    EndIf
    If player.IsInCombat()
        YSMR_Show(YSMR_Combat, 0.0)
        Return False
    EndIf
    If player.GetActorValue("DragonSouls") < 1.0
        YSMR_Show(YSMR_NoSouls, 0.0)
        Return False
    EndIf
    Return True
EndFunction

Function YSMR_Exchange(Actor player)
    ; Keep the 1.8.0 list indices. Its old portal page is retired.
    Message gifts = YSMR_Pages.GetAt(1) as Message
    Message receipt = YSMR_Pages.GetAt(6) as Message
    If !gifts || !receipt
        Return
    EndIf
    While YSMR_CanSpend(player)
        Int choice = YSMR_Show(gifts, player.GetActorValue("DragonSouls"))
        If choice < 0 || choice > 3
            Return
        EndIf
        Message confirm = YSMR_Pages.GetAt(choice + 2) as Message
        If !confirm
            Return
        EndIf
        If YSMR_Show(confirm, 0.0) == 1
            If !YSMR_CanSpend(player)
                Return
            EndIf
            player.ModActorValue("DragonSouls", -1.0)
            If choice == 0
                player.ModActorValue("Health", 10.0)
            ElseIf choice == 1
                player.ModActorValue("Magicka", 10.0)
            ElseIf choice == 2
                player.ModActorValue("Stamina", 10.0)
            Else
                Game.AddPerkPoints(1)
            EndIf
            If YSMR_Reward
                YSMR_Reward.Cast(player, None)
            EndIf
            If YSMR_Show(receipt, player.GetActorValue("DragonSouls")) != 1
                Return
            EndIf
        EndIf
    EndWhile
EndFunction

Int Function YSMR_Show(Message page, Float souls)
    Return page.Show(souls, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
EndFunction
