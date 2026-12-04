# See examples at
#   https://github.com/PlayTazUO/PublicLegionScripts/
# Or documentation at
#   https://tazuo.org/legion/legionapi/
import API

AXE_GRAPHICS = [
    0x0F47,  # Battle Axe
    0x0F43,  # Hatchet
    0x0F44,  # Hatchet / Axe variant
    0x0F45,  # Executioner's Axe
    0x0F4B,  # Double Axe
    0x0F4D,  # Bardiche
    0x0E85,  # Pickaxe (included if you ever share a tool list)
]

OFFSETS = {
    "north":     (0, -1),
    "right":     (1, -1),
    "northeast": (1, -1),
    "east":      (1, 0),
    "down":      (1, 1),
    "southeast": (1, 1),
    "south":     (0, 1),
    "left":      (-1, 1),
    "southwest": (-1, 1),
    "west":      (-1, 0),
    "up":        (-1, -1),
    "northwest": (-1, -1)
}

def find_axe():
    held = API.FindLayer("OneHanded", API.Player.Serial) or API.FindLayer("TwoHanded", API.Player.Serial)
    if held and getattr(held, "Graphic", 0) in AXE_GRAPHICS:
        return held
    for graphic in AXE_GRAPHICS:
        found = API.FindType(graphic, API.Backpack)
        if found:
            return found
    return None

axe = find_axe()

if axe:
    API.UseObject(axe)
    if API.WaitForTarget(timeout=1500):
        dir_name = str(API.Player.Direction).lower().strip()
        dx, dy = OFFSETS.get(dir_name, (0, 1))
        
        # Calculate world coordinate in front of you
        tx = API.Player.Position.X + dx
        ty = API.Player.Position.Y + dy
        
        # Look for tree statics at that coordinate
        statics = API.GetStaticsAt(tx, ty)
        if statics and len(statics) > 0:
            # Target the topmost static object at that location
            top_static = statics[0]
            API.Target(tx, ty, top_static.Z, top_static.Graphic)
        else:
            # Fallback to direct tile target if no static list is returned
            API.TargetTileRel(dx, dy)
else:
    API.SysMsg("Axe not found!", 32)