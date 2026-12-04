import API
import time
import re

SCROLL_GRAPHICS = [0x14ED, 0x14EE]
COORD_REGEX = re.compile(r'\(\s*(\d{1,4})\s*,\s*(\d{1,4})\s*\)')
FACET_REGEX = re.compile(r'(Trammel|Felucca)', re.IGNORECASE)
SECTOR_KEYS = ["N_W", "N_MID", "N_E", "MID_W", "MID_MID", "MID_E", "S_W", "S_MID", "S_E"]

pouches = []
for key in SECTOR_KEYS:
    val = API.GetPersistentVar(f"SOS_POUCH_{key}", "0", API.PersistentVar.Char)
    if val and val != "0":
        pouches.append(int(val))

if not pouches:
    API.SysMsg("No saved pouches found! Run your sorter first.", 32)
    API.Stop()

API.SysMsg(f"Scanning {len(pouches)} pouches for active SOS stock...", 88)
mapped_count = 0

for p_serial in pouches:
    if API.StopRequested:
        break

    API.UseObject(p_serial)
    time.sleep(0.25)

    items = API.ItemsInContainer(p_serial)
    if not items:
        continue

    for item in items:
        if API.StopRequested:
            break
        if item.Graphic in SCROLL_GRAPHICS:
            props = ""
            for _ in range(6):
                props = API.ItemNameAndProps(item.Serial)
                if props and "(" in props:
                    break
                time.sleep(0.15)

            match = COORD_REGEX.search(props)
            if match:
                x = int(match.group(1))
                y = int(match.group(2))
                facet_match = FACET_REGEX.search(props)
                map_id = 0 if (facet_match and facet_match.group(1).lower() == "felucca") else API.GetMap()
                label = f"SOS ({x},{y})"

                API.AddMapMarker(label, x, y, map_id)
                mapped_count += 1

API.SysMsg(f"Done! Placed {mapped_count} markers on your world map.", 68)