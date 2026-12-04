import API
import time
import re

MAP_GRAPHICS = {0x14EB, 0x14EC, 0x14ED, 0x14EE}

CONTAINER_GRAPHICS = {
    0x0E75, 0x0E76, 0x0E79, 0x0E7D, 0x0E7E, 0x0E80, 0x09B0, 0x09A8,
    0x09A9, 0x09AA, 0x0E40, 0x0E41, 0x0E42, 0x0E43, 0x0E3C, 0x0E3D,
    0x09B2, 0x24DA, 0x24DB, 0x2DF3, 0x2DF4, 0x0E7C, 0x0E7A, 0x0E77
}

CONTAINER_WORDS = ["backpack", "bag", "pouch", "box", "chest", "crate", "basket", "barrel", "tub"]

COORD_REGEX = re.compile(r'(?:X:\s*(\d{1,4})[,\s]+Y:\s*(\d{1,4})|\(\s*(\d{1,4})\s*,\s*(\d{1,4})\s*\))', re.IGNORECASE)
FACET_REGEX = re.compile(r'\b(Trammel|Felucca|Ilshenar|Malas|Tokuno|Ter\s*Mur)\b', re.IGNORECASE)

TIER_MAP = {
    "level 1": 1, "stash": 1, "plainly": 1,
    "level 2": 2, "supply": 2, "expertly": 2, "adeptly": 2,
    "level 3": 3, "cache": 3, "cleverly": 3, "deviously": 3,
    "level 4": 4, "hoard": 4, "ingeniously": 4,
    "level 5": 5, "trove": 5, "diabolically": 5
}

TIER_REGEX = re.compile(r'(Level\s*[1-5]|Stash|Supply|Cache|Hoard|Trove|Plainly|Expertly|Adeptly|Cleverly|Deviously|Ingeniously|Diabolically)', re.IGNORECASE)

FACET_MAP = {
    "felucca": 0,
    "trammel": 1,
    "ilshenar": 2,
    "malas": 3,
    "tokuno": 4,
    "ter mur": 5
}

def parse_level(text):
    m = TIER_REGEX.search(text)
    if m:
        key = m.group(1).lower().strip()
        lvl = TIER_MAP.get(key)
        if lvl:
            return f" [Level {lvl}]"
    return ""

scanned_containers = set()
all_maps = []
opened_pouches = 0

def scan_container(container_serial):
    global opened_pouches
    if API.StopRequested or container_serial in scanned_containers:
        return
    scanned_containers.add(container_serial)

    # Check if already cached; otherwise open with retry against server cooldown
    items = API.ItemsInContainer(container_serial)
    if not items or len(items) == 0:
        for attempt in range(3):
            API.UseObject(container_serial)
            for _ in range(10):
                time.sleep(0.15)
                items = API.ItemsInContainer(container_serial)
                if items and len(items) > 0:
                    break
            if items and len(items) > 0:
                break
            time.sleep(0.5)

    if not items:
        return

    opened_pouches += 1

    for item in items:
        if API.StopRequested:
            break

        props = ""
        for _ in range(8):
            props = API.ItemNameAndProps(item.Serial)
            if props and len(props.strip()) > 0:
                break
            time.sleep(0.12)

        name_line = props.splitlines()[0] if props else ""
        graphic = getattr(item, "Graphic", 0)

        is_sub = (
            graphic in CONTAINER_GRAPHICS or
            any(w in name_line.lower() for w in CONTAINER_WORDS)
        )

        if is_sub:
            scan_container(item.Serial)
            continue

        if not props:
            continue

        is_map = (graphic in MAP_GRAPHICS) or ("treasure map" in props.lower())
        if is_map:
            all_maps.append((item, props))

API.SysMsg("Target your Metal Chest holding the map pouches...", 88)
root_serial = API.RequestTarget(timeout=10)
if not root_serial or root_serial == 0:
    API.SysMsg("Targeting cancelled.", 32)
    API.Stop()

API.SysMsg("Opening all 11 pouches and reading maps...", 68)
scan_container(root_serial)

facet_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
marked_list = []
completed_count = 0

for item, props in all_maps:
    # Re-read props once in case full OPL finished arriving
    fresh_props = API.ItemNameAndProps(item.Serial)
    if fresh_props and len(fresh_props) > len(props):
        props = fresh_props

    if "completed by" in props.lower():
        completed_count += 1
        continue

    coord_match = COORD_REGEX.search(props)
    if not coord_match:
        API.SysMsg(f"Skipped (undecoded): {props.splitlines()[0]}", 38)
        continue

    x = int(coord_match.group(1) or coord_match.group(3))
    y = int(coord_match.group(2) or coord_match.group(4))

    facet_match = FACET_REGEX.search(props)
    if not facet_match:
        API.SysMsg(f"Skipped (no facet): {props}", 38)
        continue

    facet_key = re.sub(r'\s+', ' ', facet_match.group(1).lower().strip())
    map_id = FACET_MAP.get(facet_key, 1)

    lvl_tag = parse_level(props)
    if map_id == 0:
        prefix = "FEL T-Map"
    elif map_id == 3:
        prefix = "MALAS T-Map"
    else:
        prefix = "T-Map"

    label = f"{prefix}{lvl_tag} ({x},{y})"
    marked_list.append((label, x, y, map_id))
    facet_counts[map_id] = facet_counts.get(map_id, 0) + 1

for label, x, y, map_id in marked_list:
    API.AddMapMarker(label, x, y, map_id)
    time.sleep(0.03)

API.SysMsg(f"Opened {opened_pouches} containers | Skipped {completed_count} completed maps", 88)
API.SysMsg(f"Done! Marked {len(marked_list)} maps -> Tram: {facet_counts[1]} | Fel: {facet_counts[0]} | Malas: {facet_counts[3]}", 68)