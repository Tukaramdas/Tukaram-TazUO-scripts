import API
import time

# 1. Clear any stuck target cursors
API.CancelTarget()

# 2. Instant Stamina Reset (Chivalry Divine Fury)
# Snaps Stamina back to 167/167 so your Double Axe never slows down
if API.Player.Stamina < 130 and API.Player.Mana >= 10:
    API.CastSpell("Divine Fury")
    time.sleep(0.15)

# 3. High-Tier Poison Cure (Chivalry Cleanse by Fire)
# Clears Level 3-5 poison that punches through Vampiric Embrace
if getattr(API.Player, "IsPoisoned", False) and API.Player.Mana >= 10:
    API.CastSpell("Cleanse by Fire")
    if API.WaitForTarget(timeout=500):
        API.Target(API.Player.Serial)
    time.sleep(0.15)

# 4. Call Pet to Peel Aggro Off You
# Orders your 5-slot pet to guard/defend you immediately
API.Msg("all guard me")

# 5. Re-arm Whirlwind Attack so your next swing leeches off the whole pack
if API.Player.Mana >= 12:
    API.SetWarMode(True)
    API.ToggleAbility("secondary")

API.SysMsg(">>> Emergency: Stamina Reset & Pet Guard <<<", 68)