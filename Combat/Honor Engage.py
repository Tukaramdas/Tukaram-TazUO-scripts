import API

SCAN_RANGE = 10

# Native C# Notoriety enums (no string parsing issues)
PRIORITY_NOTOS = [
    API.Notoriety.Murderer,
    API.Notoriety.Enemy,
    API.Notoriety.Criminal,
]

GRAY_NOTOS = [
    API.Notoriety.Gray,
]

# Light wildlife filter so you don't honor birds/rats outside dungeons,
# while allowing ALL dungeon Gray mobs (Stone Elementals, Cave Trolls, Ettins, Orcs, etc.)
SKIP_WILDLIFE = (
    "bird", "warbler", "swift", "eagle", "crow", "raven",
    "sheep", "goat", "cow", "bull", "pig", "rabbit", "deer",
    "rat", "squirrel", "ferret", "chicken", "frog", "toad", "dolphin"
)

def _find_target():
    # 1. Priority bad guys (Red / Orange / Criminal)
    target = API.NearestMobile(PRIORITY_NOTOS, SCAN_RANGE)
    if target and not getattr(target, "IsDead", False):
        return target

    # 2. All Gray monsters (Stone Elementals, Cave Trolls, Earth Elementals, Ettins, etc.)
    grays = API.NearestMobiles(GRAY_NOTOS, SCAN_RANGE)
    if grays:
        for m in list(grays):
            if m.Serial == API.Player.Serial or getattr(m, "IsDead", False):
                continue
            name_str = str(getattr(m, "Name", "") or "").lower()
            if any(w in name_str for w in SKIP_WILDLIFE):
                continue
            return m

    return None


enemy = _find_target()

if enemy:
    hits = getattr(enemy, "Hits", 0)
    hits_max = getattr(enemy, "HitsMax", 0)
    if hits_max == 0 or hits >= hits_max:
        API.Virtue("Honor")
        if API.WaitForTarget(timeout=1000):
            API.Target(enemy)
    else:
        API.SysMsg("Target already damaged — attacking (Honor skipped).", 48)

    API.Attack(enemy)
else:
    API.SysMsg("No hostile target in range.", 38)