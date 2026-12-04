import API
import time
import re

# ==============================================================================
#                      USER CONFIGURATION: LOOT THRESHOLDS
# ==============================================================================

# 1. Minimum Max-Durability for Armor & Weapons
# Any armor/weapon with a max durability below this number stays in the chest.
# (Most CUB junk rolls 20 to 60 max dur. Set to 0 to disable).
MIN_MAX_DURABILITY = 60

# 2. Jewelry & Special Scrolls Rules
ALWAYS_LOOT_JEWELRY = True   # Always loot rings and bracelets
ALWAYS_LOOT_SCROLLS = True   # Always loot Power Scrolls, Transcendence, Alacrity, and T-Maps

# 3. Target Rarity Tiers (Set to True to Loot, False to Skip)
LOOT_TIERS = {
    "GREEN_LESSER_MAGIC": False,   # #20E31C - Lesser Magic (almost 100% CUB trash)
    "CYAN_GREATER_MAGIC": False,   # #1CE1E3 - Greater Magic (mostly filler)
    "BLUE_MAJOR_MAGIC":   False,   # #0070FF - Major Magic
    "PURPLE_LESSER_ART":  True,    # #A335EE - Lesser Artifact
    "YELLOW_GREATER_ART": True,    # #FAFF06 - Greater Artifact
    "ORANGE_MAJOR_ART":   True,    # #FF8000 - Major Artifact
    "RED_LEGENDARY_ART":  True,    # #EE0707 - Legendary Artifact
}

# 4. Safety, Delays & Container Limits
DRAG_DELAY = 0.70          # Seconds between item drops (avoids queue collisions)
CHEST_ACTIVE_RANGE = 3     # Max tiles from chest before auto-pausing (lets you run/kite)
GUARDIAN_SCAN_RANGE = 12   # Tile radius to pause when hostile guardians are alive
MIN_HP_PERCENT = 0.80      # Auto-pause if HP drops below 80%
MAX_CONTAINER_ITEMS = 125  # UO hard cap per container

# ==============================================================================
#                        END OF USER CONFIGURATION
# ==============================================================================

PICKS = 5372
SUCCESS_LOCKPICKING = ["The lock quickly yields", "This does not appear to be locked"]
SUCCESS_REMOVE_TRAP = ["You successfully render the trap", "That doesn't appear to be trapped"]
WAIT_ACTION_MSGS = ["You must wait to perform another action", "That is too far away", "cannot hold any more"]

TIER_PATTERNS = [
    ("GREEN_LESSER_MAGIC", re.compile(r'(#20E31C|Lesser Magic)', re.I)),
    ("CYAN_GREATER_MAGIC", re.compile(r'(#1CE1E3|Greater Magic)', re.I)),
    ("BLUE_MAJOR_MAGIC",   re.compile(r'(#0070FF|Major Magic)', re.I)),
    ("PURPLE_LESSER_ART",  re.compile(r'(#A335EE|Lesser Artifact)', re.I)),
    ("YELLOW_GREATER_ART", re.compile(r'(#FAFF06|Greater Artifact)', re.I)),
    ("ORANGE_MAJOR_ART",   re.compile(r'(#FF8000|Major Artifact)', re.I)),
    ("RED_LEGENDARY_ART",  re.compile(r'(#EE0707|Legendary Artifact)', re.I)),
]

DURABILITY_REGEX = re.compile(r'Durability\s+\d+\s*/\s*(\d+)', re.I)

# Global Control State
PAUSED = False
PAUSE_REASON = ""
CONTROL_GUMP = None
PAUSE_BUTTON = None
STATUS_LABEL = None
LOOT_BAG = 0


def _update_gump():
    if PAUSE_BUTTON:
        PAUSE_BUTTON.Text = "Resume" if PAUSED else "Pause"
    if STATUS_LABEL:
        STATUS_LABEL.Text = PAUSE_REASON if PAUSED else "Status: Active"


def _set_paused(state, reason="Paused (Manual)"):
    global PAUSED, PAUSE_REASON
    if PAUSED != state or PAUSE_REASON != reason:
        PAUSED = state
        PAUSE_REASON = reason if state else ""
        _update_gump()
        if state:
            API.SysMsg(f"T-Chest Looter: {reason}", 48)
        else:
            API.SysMsg("T-Chest Looter: Resumed.", 68)


def _toggle_pause():
    if PAUSED:
        _set_paused(False)
    else:
        _set_paused(True, "Paused (Manual)")


def _select_new_loot_bag(force_prompt=False):
    global LOOT_BAG
    loot_bag_serial = "0" if force_prompt else API.GetPersistentVar("CHEST_LOOT_BAG", "0", API.PersistentVar.Char)
    if not loot_bag_serial or loot_bag_serial == "0" or not API.FindItem(int(loot_bag_serial)):
        API.HeadMsg("Target your destination LOOT BAG...", API.Player)
        target_bag = API.RequestTarget(timeout=12)
        if not target_bag or target_bag == 0:
            API.HeadMsg("No bag selected.", API.Player)
            return False
        loot_bag_serial = str(target_bag)
        API.SavePersistentVar("CHEST_LOOT_BAG", loot_bag_serial, API.PersistentVar.Char)
        API.SysMsg("Loot bag saved to character!", 68)

    LOOT_BAG = int(loot_bag_serial)
    return True


def _on_change_bag_click():
    _set_paused(True, "Selecting new bag...")
    if _select_new_loot_bag(force_prompt=True):
        API.SysMsg("Switched to new loot bag. Click Resume when ready.", 68)


def _create_control_gump():
    global CONTROL_GUMP, PAUSE_BUTTON, STATUS_LABEL
    if CONTROL_GUMP:
        return
    g = API.Gumps.CreateGump(True, True, True)
    g.SetRect(120, 120, 220, 95)

    bg = API.Gumps.CreateGumpColorBox(0.75, "#1B1B1B")
    bg.SetRect(0, 0, 220, 95)
    g.Add(bg)

    title = API.Gumps.CreateGumpTTFLabel("T-Chest Looter", 15, "#FFD700", "alagard", "center", 220)
    title.SetPos(0, 6)
    g.Add(title)

    STATUS_LABEL = API.Gumps.CreateGumpTTFLabel("Status: Active", 12, "#FFFFFF", "alagard", "center", 220)
    STATUS_LABEL.SetPos(0, 28)
    g.Add(STATUS_LABEL)

    PAUSE_BUTTON = API.Gumps.CreateSimpleButton("Pause", 85, 22)
    PAUSE_BUTTON.SetPos(18, 56)
    g.Add(PAUSE_BUTTON)
    API.Gumps.AddControlOnClick(PAUSE_BUTTON, _toggle_pause)

    bag_btn = API.Gumps.CreateSimpleButton("New Bag", 85, 22)
    bag_btn.SetPos(116, 56)
    g.Add(bag_btn)
    API.Gumps.AddControlOnClick(bag_btn, _on_change_bag_click)

    API.Gumps.AddGump(g)
    CONTROL_GUMP = g
    _update_gump()


def _close_control_gump():
    global CONTROL_GUMP, PAUSE_BUTTON, STATUS_LABEL
    if CONTROL_GUMP:
        try:
            CONTROL_GUMP.Dispose()
        except Exception:
            pass
        CONTROL_GUMP = None
        PAUSE_BUTTON = None
        STATUS_LABEL = None


def _smart_sleep(seconds):
    """Sleeps in 0.1s slices while polling gump clicks and honoring manual PAUSED immediately."""
    elapsed = 0.0
    step = 0.1
    while elapsed < seconds and not API.StopRequested:
        API.ProcessCallbacks()
        while PAUSED and not API.StopRequested:
            API.ProcessCallbacks()
            time.sleep(0.15)
        time.sleep(step)
        elapsed += step


def HasActiveGuardians(scan_range=GUARDIAN_SCAN_RANGE):
    mobiles = API.GetAllMobiles()
    if not mobiles:
        return False

    for m in mobiles:
        if m.Serial == API.Player.Serial:
            continue
        if m.Notoriety in [1, 2]:
            continue
        if m.Notoriety in [3, 4, 5, 6] and m.Distance <= scan_range and not m.IsDead:
            return True
    return False


def _wait_for_autoloot_quiet(quiet_seconds=1.8):
    """Waits until AutoLoot stops moving items / triggering action waits."""
    if STATUS_LABEL:
        STATUS_LABEL.Text = "AutoLoot active - yielding..."
    quiet_elapsed = 0.0
    while quiet_elapsed < quiet_seconds and not API.StopRequested:
        API.ProcessCallbacks()
        if PAUSED or HasActiveGuardians(GUARDIAN_SCAN_RANGE):
            return
        if getattr(API.Player, "Holding", False) or API.InJournalAny(WAIT_ACTION_MSGS, True):
            quiet_elapsed = 0.0
        else:
            quiet_elapsed += 0.25
        time.sleep(0.25)
    _update_gump()


def GetContainerItemCount(container_serial):
    items = API.ItemsInContainer(container_serial)
    return len(items) if items else 0


def CheckCapacityOrPause(dest_bag):
    bag_obj = API.FindItem(dest_bag)
    if not bag_obj:
        _set_paused(True, "Loot bag missing! Click New Bag")
        return False

    bag_count = GetContainerItemCount(dest_bag)
    if bag_count >= MAX_CONTAINER_ITEMS:
        API.HeadMsg("LOOT BAG FULL (125/125)! Empty or pick New Bag", API.Player, 38)
        _set_paused(True, "Bag Full (125/125)")
        return False

    if dest_bag != API.Backpack:
        bp_count = GetContainerItemCount(API.Backpack)
        if bp_count >= MAX_CONTAINER_ITEMS:
            API.HeadMsg("BACKPACK FULL (125/125)! Make room & Resume", API.Player, 38)
            _set_paused(True, "Backpack Full (125/125)")
            return False

    if API.Player.Weight >= (API.Player.WeightMax - 5):
        API.HeadMsg("OVERWEIGHT! Offload items & Resume", API.Player, 38)
        _set_paused(True, "Overweight! Offload & Resume")
        return False

    return True


def WaitUntilSafeAndReady(chest_serial, dest_bag=None):
    """Handles manual pause, bag capacity, kiting distance, and guardians."""
    auto_paused_for_danger = False

    while not API.StopRequested:
        API.ProcessCallbacks()

        # 1. Respect manual or capacity pause
        if PAUSED:
            time.sleep(0.15)
            continue

        # 2. Check 125-item cap & weight limit (skipped during lockpick/untrap)
        if dest_bag is not None and not CheckCapacityOrPause(dest_bag):
            continue

        # 3. Check danger / kiting away from chest
        chest = API.FindItem(chest_serial)
        if not chest:
            return False

        hp_ratio = (API.Player.Hits / float(API.Player.HitsMax)) if API.Player.HitsMax > 0 else 1.0
        guardians_near = HasActiveGuardians(GUARDIAN_SCAN_RANGE)
        too_far = (chest.Distance > CHEST_ACTIVE_RANGE)

        if guardians_near or hp_ratio < MIN_HP_PERCENT or too_far:
            if not auto_paused_for_danger:
                if too_far:
                    reason = f"Away from chest ({chest.Distance} tiles) - waiting..."
                elif guardians_near:
                    reason = "Guardians nearby - waiting..."
                else:
                    reason = "Low HP - waiting to heal..."
                API.SysMsg(f"Auto-Paused: {reason}", 48)
                if STATUS_LABEL:
                    STATUS_LABEL.Text = reason
                auto_paused_for_danger = True

            time.sleep(0.25)
            continue

        if auto_paused_for_danger:
            API.SysMsg("Area clear & in range. Waiting for AutoLoot...", 68)
            _wait_for_autoloot_quiet(2.0)
            auto_paused_for_danger = False
            _update_gump()

        return True

    return False


def SafeMoveItem(item_serial, chest_serial, dest_bag, max_retries=12):
    for _ in range(max_retries):
        if API.StopRequested:
            return False

        if not WaitUntilSafeAndReady(chest_serial, dest_bag):
            return False

        # Yield cursor if client or AutoLoot is holding an item
        while getattr(API.Player, "Holding", False) and not API.StopRequested:
            API.ProcessCallbacks()
            time.sleep(0.2)

        API.ClearJournal()
        try:
            API.MoveItem(item_serial, dest_bag)
            _smart_sleep(DRAG_DELAY)

            # AutoLoot collision detected -> yield until AutoLoot finishes its current corpse
            if API.InJournalAny(WAIT_ACTION_MSGS, True):
                _wait_for_autoloot_quiet(1.5)
                continue

            check_item = API.FindItem(item_serial)
            if not check_item or check_item.Container != chest_serial:
                return True
        except Exception:
            _smart_sleep(0.6)

    return False


def _is_item_wanted(props):
    lower_props = props.lower()
    name_line = props.splitlines()[0].lower() if props else ""
    is_jewelry = ("ring" in name_line or "bracelet" in name_line)

    if ALWAYS_LOOT_JEWELRY and is_jewelry:
        return True

    if ALWAYS_LOOT_SCROLLS and (
        "scroll of transcendence" in lower_props
        or "scroll of alacrity" in lower_props
        or "power scroll" in lower_props
        or "powerscroll" in lower_props
        or "treasure map" in lower_props
    ):
        return True

    if MIN_MAX_DURABILITY > 0 and not is_jewelry:
        dur_match = DURABILITY_REGEX.search(props)
        if dur_match:
            max_dur = int(dur_match.group(1))
            if max_dur < MIN_MAX_DURABILITY:
                return False

    for tier_key, regex in TIER_PATTERNS:
        if regex.search(props):
            return LOOT_TIERS.get(tier_key, False)

    return False


def LootChest(chest_serial, dest_bag):
    while not API.StopRequested:
        if not WaitUntilSafeAndReady(chest_serial, dest_bag):
            break

        chest = API.FindItem(chest_serial)
        if not chest:
            break

        if 1 < chest.Distance <= CHEST_ACTIVE_RANGE:
            API.Pathfind(chest.X, chest.Y, chest.Z, 1)
            while API.Pathfinding() and not API.StopRequested:
                API.ProcessCallbacks()
                API.Pause(0.1)

        items = API.ItemsInContainer(chest_serial)
        if not items:
            API.UseObject(chest_serial)
            _smart_sleep(0.6)
            items = API.ItemsInContainer(chest_serial)
            if not items:
                break

        wanted_remaining = False
        unreadable_props = False

        for it in items:
            if API.StopRequested:
                break

            if not WaitUntilSafeAndReady(chest_serial, LOOT_BAG):
                wanted_remaining = True
                break

            props = ""
            for _ in range(8):
                API.ProcessCallbacks()
                while PAUSED and not API.StopRequested:
                    API.ProcessCallbacks()
                    time.sleep(0.15)
                props = API.ItemNameAndProps(it.Serial)
                if props and len(props.strip()) > 0:
                    break
                _smart_sleep(0.1)

            if not props or len(props.strip()) == 0:
                unreadable_props = True
                continue

            if _is_item_wanted(props):
                wanted_remaining = True
                SafeMoveItem(it.Serial, chest_serial, LOOT_BAG)

        # NEVER exit if wanted items are still inside, props failed to load, or guardians/pause are active
        if not wanted_remaining and not unreadable_props and not PAUSED and not HasActiveGuardians(GUARDIAN_SCAN_RANGE):
            break

        _smart_sleep(0.4)


def Unlock(what):
    while not API.StopRequested:
        if not WaitUntilSafeAndReady(what):
            return
        if API.FindType(PICKS, API.Backpack):
            API.ClearJournal()
            API.UseObject(API.Found)
            if API.WaitForTarget(timeout=2000):
                API.Target(what)
            _smart_sleep(3.0)
            if API.InJournalAny(SUCCESS_LOCKPICKING):
                return
            _smart_sleep(8.5)
        else:
            API.SysMsg("Out of lockpicks!", 32)
            return


def UnTrap(what):
    while not API.StopRequested:
        if not WaitUntilSafeAndReady(what):
            return
        API.ClearJournal()
        API.UseSkill("Remove Trap")
        if API.WaitForTarget(timeout=2000):
            API.Target(what)
        _smart_sleep(3.0)
        if API.InJournalAny(SUCCESS_REMOVE_TRAP):
            return
        _smart_sleep(8.5)


# --- Main Entry Point ---
if not _select_new_loot_bag(force_prompt=False):
    API.Stop()

_create_control_gump()

try:
    API.HeadMsg("Target a chest to open and loot", API.Player)
    targ = API.RequestTarget(timeout=10)

    if targ:
        item = API.FindItem(targ)
        if item and item.Distance > 1:
            API.Pathfind(item.X, item.Y, item.Z, 1)
            while API.Pathfinding() and not API.StopRequested:
                API.ProcessCallbacks()
                API.Pause(0.1)

        Unlock(targ)
        UnTrap(targ)

        if WaitUntilSafeAndReady(targ, LOOT_BAG):
            API.UseObject(targ)
            _smart_sleep(1.0)
            API.AutoLootContainer(targ)
            _smart_sleep(0.5)

        LootChest(targ, LOOT_BAG)
        API.SysMsg("Chest looting complete.", 68)
finally:
    _close_control_gump()