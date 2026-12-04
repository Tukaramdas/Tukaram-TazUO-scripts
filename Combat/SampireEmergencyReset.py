# See examples at
#   https://github.com/PlayTazUO/PublicLegionScripts/
# Or documentation at
#   https://tazuo.org/legion/legionapi/
import API
import time

# 1. Clear any stuck targeting crosshairs
API.CancelTarget()

# 2. Layer 1: Defensive Shield (Bushido Evasion)
# Casts only if Evasion is not running and off its cooldown
if not API.BuffExists("Evasion") and API.Player.Mana >= 10:
    API.CastSpell("Evasion")
    time.sleep(0.12)

# 3. Layer 2: Instant Stamina Recovery (Chivalry Divine Fury)
# Instantly resets Stamina to 100% to snap Double Axe back to 1.25s swing delay
if API.Player.Stamina < 120 and API.Player.Mana >= 12:
    API.CastSpell("Divine Fury")
    time.sleep(0.12)

# 4. Layer 3: Poison Cure (Chivalry Cleanse by Fire)
if getattr(API.Player, "IsPoisoned", False) and API.Player.Mana >= 10:
    API.CastSpell("Cleanse by Fire")
    if API.WaitForTarget(timeout=500):
        API.Target(API.Player.Serial)
    time.sleep(0.12)

# 5. Layer 4: Guaranteed Leech Connector (Bushido Lightning Strike)
# In TazUO, check IsSpellActive rather than BuffExists for combat toggles!
# If already primed, we leave it alone so it doesn't trip "You must wait before trying again"
is_ls_ready = API.IsSpellActive("Lightning Strike") if hasattr(API, "IsSpellActive") else API.BuffExists("Lightning Strike")

if not is_ls_ready and API.Player.Mana >= 4:
    API.CastSpell("Lightning Strike")


API.SysMsg(">>> Emergency Combat Reset Activated <<<", 68)