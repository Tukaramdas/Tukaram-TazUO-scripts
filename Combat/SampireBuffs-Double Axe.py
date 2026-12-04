import API
import time

# ==============================================================================
#                              CONFIGURATION
# ==============================================================================
MELEE_SCAN_RANGE = 2          # Tiles around player to count adjacent targets for Whirlwind/Double Strike
BUFF_SCAN_RANGE = 4           # Tiles around player to trigger buffs (0 targets = idle/no cast)
MIN_MANA_SPECIAL = 14         # Minimum mana required to queue Whirlwind / Double Strike
WHIRLWIND_THRESHOLD = 2       # 2+ hostiles in melee -> Whirlwind; 1 hostile -> Double Strike

# Strictly target actual bad guys (Red = Murderer, Orange = Enemy, Dark Gray = Criminal)
# Excludes White-glow neutral animals (Gray/Animal), Blue (Innocent), and Green (Friend/Pets)
BAD_GUY_NOTORIETIES = {"enemy", "murderer", "criminal", "red", "orange", "4", "5", "6"}
GRAY_NOTORIETIES = {"gray", "grey", "3"}

# Set True only if your shard spawns real dungeon monsters as Gray and you want them counted
INCLUDE_GRAY_MONSTERS = False
IGNORE_GRAY_KEYWORDS = (
    "bird", "warbler", "swift", "eagle", "crow", "raven", "magpie", "toucan", "parrot", "chicken",
    "bear", "wolf", "panther", "cougar", "cat", "dog", "fox",
    "sheep", "goat", "cow", "bull", "pig", "boar", "deer", "hart", "hind",
    "rabbit", "jackrabbit", "squirrel", "ferret", "rat", "horse", "llama",
    "frog", "toad", "snake", "gorilla", "walrus", "dolphin"
)

# Optional Bushido Stance / Heal toggles for Sampire:
USE_CONFIDENCE_HEAL = True    # Casts Bushido Confidence if HP drops below CONFIDENCE_HP_PCT
CONFIDENCE_HP_PCT = 0.75      # Trigger Confidence when below 75% HP
USE_COUNTER_ATTACK = False    # Set True if you want Counter Attack active when mana >= 18
# ==============================================================================

PAUSED = False
STOP_SCRIPT = False
CONTROL_GUMP = None
PAUSE_BUTTON = None
STATUS_LABEL = None
MODE_LABEL = None


def _is_hostile_mobile(m):
    """Returns True if mobile should be treated as a hostile target."""
    noto_str = str(getattr(m, "Notoriety", "")).lower().split(".")[-1]
    if noto_str in BAD_GUY_NOTORIETIES:
        return True

    if INCLUDE_GRAY_MONSTERS and noto_str in GRAY_NOTORIETIES:
        name_str = str(getattr(m, "Name", "") or "").lower()
        if any(kw in name_str for kw in IGNORE_GRAY_KEYWORDS):
            return False
        return True

    return False


def _count_nearby_hostiles(scan_range):
    """Counts living hostile targets within scan_range."""
    mobiles = API.GetAllMobiles()
    if not mobiles:
        return 0

    count = 0
    player_serial = API.Player.Serial

    for m in list(mobiles):
        if m.Serial == player_serial:
            continue
        if getattr(m, "IsDead", False):
            continue
        dist = getattr(m, "Distance", 99)
        if dist > scan_range:
            continue

        if _is_hostile_mobile(m):
            count += 1

    return count


def _update_gump(mode_text=None):
    if PAUSE_BUTTON:
        PAUSE_BUTTON.Text = "Resume" if PAUSED else "Pause"
    if STATUS_LABEL:
        if STOP_SCRIPT:
            STATUS_LABEL.Text = "Stopping..."
        elif PAUSED:
            STATUS_LABEL.Text = "Status: Paused"
        elif not API.Player.InWarMode:
            STATUS_LABEL.Text = "Status: Peace (Idle)"
        else:
            STATUS_LABEL.Text = "Status: Active (War)"
    if MODE_LABEL and mode_text is not None:
        MODE_LABEL.Text = mode_text


def _toggle_pause():
    global PAUSED, last_mode_text
    PAUSED = not PAUSED
    if PAUSED:
        last_mode_text = "Special: Paused"
        _update_gump("Special: Paused")
    else:
        cur_war = bool(API.Player.InWarMode)
        mode = "Special: Peace" if not cur_war else "Special: Scanning"
        last_mode_text = mode
        _update_gump(mode)
    API.SysMsg("Sampire Buffs: Paused." if PAUSED else "Sampire Buffs: Resumed.", 48 if PAUSED else 68)


def _end_script():
    global STOP_SCRIPT
    STOP_SCRIPT = True
    _update_gump("Special: Stopped")
    API.SysMsg("Sampire Buffs: Stopped.", 38)
    if CONTROL_GUMP:
        try:
            CONTROL_GUMP.Dispose()
        except Exception:
            pass
    API.Stop()


def _create_control_gump():
    global CONTROL_GUMP, PAUSE_BUTTON, STATUS_LABEL, MODE_LABEL
    if CONTROL_GUMP:
        return

    g = API.Gumps.CreateGump(True, True, True)
    g.SetRect(120, 120, 210, 112)

    bg = API.Gumps.CreateGumpColorBox(0.75, "#1B1B1B")
    bg.SetRect(0, 0, 210, 112)
    g.Add(bg)

    title = API.Gumps.CreateGumpTTFLabel("Sampire Buffs", 15, "#FFD700", "alagard", "center", 210)
    title.SetPos(0, 6)
    g.Add(title)

    STATUS_LABEL = API.Gumps.CreateGumpTTFLabel("Status: Active", 12, "#FFFFFF", "alagard", "center", 210)
    STATUS_LABEL.SetPos(0, 26)
    g.Add(STATUS_LABEL)

    MODE_LABEL = API.Gumps.CreateGumpTTFLabel("Special: Waiting", 12, "#7CFC00", "alagard", "center", 210)
    MODE_LABEL.SetPos(0, 44)
    g.Add(MODE_LABEL)

    PAUSE_BUTTON = API.Gumps.CreateSimpleButton("Pause", 84, 22)
    PAUSE_BUTTON.SetPos(14, 72)
    g.Add(PAUSE_BUTTON)
    API.Gumps.AddControlOnClick(PAUSE_BUTTON, _toggle_pause)

    end_btn = API.Gumps.CreateSimpleButton("End", 84, 22)
    end_btn.SetPos(112, 72)
    g.Add(end_btn)
    API.Gumps.AddControlOnClick(end_btn, _end_script)

    API.Gumps.AddGump(g)
    CONTROL_GUMP = g
    _update_gump()


def _smart_sleep(seconds):
    elapsed = 0.0
    step = 0.1
    while elapsed < seconds and not API.StopRequested and not STOP_SCRIPT:
        API.ProcessCallbacks()
        time.sleep(step)
        elapsed += step


_create_control_gump()
API.SysMsg("Sampire Combat & Special Loop: ACTIVE", 68)

last_consecrate = 0.0
last_fury = 0.0
last_confidence = 0.0
last_counter = 0.0
last_special_toggle = 0.0
last_war_state = None
last_mode_text = ""

while not API.StopRequested and not STOP_SCRIPT:
    API.ProcessCallbacks()
    now = time.time()

    if not PAUSED:
        cur_war = bool(API.Player.InWarMode)
        if cur_war != last_war_state:
            last_war_state = cur_war
            mode = "Special: Peace" if not cur_war else "Special: Scanning"
            last_mode_text = mode
            _update_gump(mode)

    if not PAUSED and API.Player.InWarMode and not API.Player.IsDead:
        nearby_hostiles = _count_nearby_hostiles(BUFF_SCAN_RANGE)

        # Idle completely when no real bad guys are within BUFF_SCAN_RANGE
        if nearby_hostiles == 0:
            mode_text = "Idle: No Target"
        else:
            # 1. Maintain Consecrate Weapon (every 9.5s while bad guys are nearby)
            if (now - last_consecrate) >= 9.5 and API.Player.Mana >= 8:
                API.ClearJournal()
                API.CastSpell("Consecrate Weapon")
                _smart_sleep(0.7)
                if API.InJournal("Consecrus Arma"):
                    last_consecrate = time.time()

            # 2. Maintain Divine Fury (when Stamina dips below 130 while bad guys are nearby)
            if API.Player.Stamina < 130 and (now - last_fury) >= 4.0 and API.Player.Mana >= 8:
                API.ClearJournal()
                API.CastSpell("Divine Fury")
                _smart_sleep(0.7)
                if API.InJournal("Divinum Furis"):
                    last_fury = time.time()

            # 3. Optional Bushido Confidence emergency regen (when HP < 75%)
            if USE_CONFIDENCE_HEAL and API.Player.HitsMax > 0:
                hp_pct = float(API.Player.Hits) / float(API.Player.HitsMax)
                if hp_pct < CONFIDENCE_HP_PCT and (now - last_confidence) >= 4.5 and API.Player.Mana >= 8:
                    API.CastSpell("Confidence")
                    last_confidence = time.time()
                    _smart_sleep(0.3)

            # 4. Optional Bushido Counter Attack (off by default to prioritize Whirlwind/Double Strike mana)
            if USE_COUNTER_ATTACK and (now - last_counter) >= 5.0 and API.Player.Mana >= 18:
                API.CastSpell("Counter Attack")
                last_counter = time.time()
                _smart_sleep(0.3)

            # 5. Auto-Queue Double Axe Weapon Special based on melee range enemy count
            # Double Axe: Primary = Double Strike | Secondary = Whirlwind Attack
            melee_hostiles = _count_nearby_hostiles(MELEE_SCAN_RANGE)

            if melee_hostiles == 0:
                mode_text = f"Closing In ({nearby_hostiles})"
            elif melee_hostiles >= WHIRLWIND_THRESHOLD:
                mode_text = f"Special: Whirlwind ({melee_hostiles})"
                if API.Player.Mana >= MIN_MANA_SPECIAL and not API.SecondaryAbilityActive() and (now - last_special_toggle) >= 0.4:
                    API.ToggleAbility("secondary")
                    last_special_toggle = now
            else:
                mode_text = "Special: Double Strike (1)"
                if API.Player.Mana >= MIN_MANA_SPECIAL and not API.PrimaryAbilityActive() and (now - last_special_toggle) >= 0.4:
                    API.ToggleAbility("primary")
                    last_special_toggle = now

        if mode_text != last_mode_text:
            last_mode_text = mode_text
            _update_gump(mode_text)

    _smart_sleep(0.2)

if CONTROL_GUMP:
    try:
        CONTROL_GUMP.Dispose()
    except Exception:
        pass