# See examples at
#   https://github.com/PlayTazUO/PublicLegionScripts/
# Or documentation at
#   https://tazuo.org/legion/legionapi/
import API
import time
import os
import re

# Comprehensive list of UO container graphic IDs (bags, pouches, backpacks, boxes, chests, crates)
CONTAINER_GRAPHICS = {
    0x0E75, 0x0E76, 0x0E79, 0x0E7D, 0x0E7E, 0x0E80, 0x09B0, 0x09A8,
    0x09A9, 0x09AA, 0x0E40, 0x0E41, 0x0E42, 0x0E43, 0x0E3C, 0x0E3D,
    0x09B2, 0x24DA, 0x24DB, 0x2DF3, 0x2DF4, 0x0E7C, 0x0E7A, 0x0E77
}

CONTAINER_WORDS = ["backpack", "bag", "pouch", "box", "chest", "crate", "basket", "barrel", "tub"]

# --- Step 1: Multi-Container Selection ---
root_containers = []
API.SysMsg("Target top-level containers one by one. Press ESC or target ground when done.", 88)

while not API.StopRequested:
    API.SysMsg(f"Target container #{len(root_containers) + 1} (or ESC to finish)...", 68)
    c_serial = API.RequestTarget(timeout=8)

    if not c_serial or c_serial == 0:
        break

    if c_serial not in root_containers:
        root_containers.append(c_serial)
        API.SysMsg(f"Container #{len(root_containers)} added! ({hex(c_serial)})", 68)
        time.sleep(0.2)
    else:
        API.SysMsg("Container already selected, choose another or finish.", 38)

if not root_containers:
    API.SysMsg("No containers selected! Exporter cancelled.", 32)
    API.Stop()

# --- Step 2: Auto-Incrementing File Path ---
desktop = os.path.join(os.path.expanduser("~"), "Desktop")
base_name = "loot_inventory"
ext = ".csv"

index = 1
csv_path = os.path.join(desktop, f"{base_name}_{index}{ext}")
while os.path.exists(csv_path):
    index += 1
    csv_path = os.path.join(desktop, f"{base_name}_{index}{ext}")

def get_val(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(1) if m else "0"

def get_col_letter(col_idx):
    col_num = col_idx + 1
    col_letter = ""
    while col_num > 0:
        col_num, rem = divmod(col_num - 1, 26)
        col_letter = chr(65 + rem) + col_letter
    return col_letter

# All Properties moved to Column A; Serial stays on the far right
HEADERS = [
    "All Properties",
    "Location Path",
    "Item Name",
    "Durability Tag",
    # Resists
    "Phys Resist",
    "Fire Resist",
    "Cold Resist",
    "Pois Resist",
    "Nrgy Resist",
    # Stats & Pools
    "Mana Inc",
    "Mana Regen",
    "Stam Inc",
    "Stam Regen",
    "HP Inc",
    "HP Regen",
    "Str Bonus",
    "Dex Bonus",
    "Int Bonus",
    # Combat & Casting
    "HCI%",
    "DCI%",
    "DI%",
    "SSI%",
    "FC",
    "FCR",
    "LMC%",
    "LRC%",
    # Leech & Weapon Specifics
    "HML%",
    "HLL%",
    "HSL%",
    "Spell Channeling",
    "Slayer",
    # Armor & Skills
    "Mage Armor",
    "Skills",
    # Far-Right Identifier
    "Serial"
]

rows = []
scanned_containers = set()

def scan_container(container_serial, path_name):
    if API.StopRequested:
        return

    if container_serial in scanned_containers:
        return
    scanned_containers.add(container_serial)

    # 1. Open container
    API.UseObject(container_serial)

    # 2. Wait up to 2 seconds for server to populate items
    items = []
    for _ in range(10):
        time.sleep(0.2)
        items = API.ItemsInContainer(container_serial)
        if items and len(items) > 0:
            break

    if not items:
        return

    for item in items:
        if API.StopRequested:
            break

        # Tooltip wait loop (up to 1.2s for client tooltip packet)
        props = ""
        for _ in range(8):
            props = API.ItemNameAndProps(item.Serial)
            if props and len(props.strip()) > 0:
                break
            time.sleep(0.15)

        name_line = props.splitlines()[0] if props else "Unknown"

        # Check sub-containers
        graphic = getattr(item, "Graphic", 0)
        is_sub = (
            graphic in CONTAINER_GRAPHICS or 
            any(w in name_line.lower() for w in CONTAINER_WORDS)
        )

        if is_sub:
            sub_label = name_line if name_line != "Unknown" else f"SubBag({hex(item.Serial)})"
            scan_container(item.Serial, f"{path_name} -> {sub_label}")
            continue

        if not props:
            continue

        # Durability Flags
        flags = []
        for flag in ["Antique", "Prized", "Cursed", "Brittle", "Cannot be Repaired"]:
            if flag.lower() in props.lower():
                flags.append(flag)
        flag_str = "/".join(flags) if flags else "Clean"

        # Resists
        phys = get_val(r"Physical Resist (\d+)%?", props)
        fire = get_val(r"Fire Resist (\d+)%?", props)
        cold = get_val(r"Cold Resist (\d+)%?", props)
        pois = get_val(r"Poison Resist (\d+)%?", props)
        nrgy = get_val(r"Energy Resist (\d+)%?", props)

        # Stats & Pools
        mana_inc = get_val(r"Mana Increase (\d+)", props)
        mr = get_val(r"Mana Regeneration (\d+)", props)
        stam_inc = get_val(r"Stamina Increase (\d+)", props)
        sr = get_val(r"Stamina Regeneration (\d+)", props)
        hp_inc = get_val(r"Hit Point Increase (\d+)", props)
        hpr = get_val(r"Hit Point Regeneration (\d+)", props)
        str_bonus = get_val(r"Strength Bonus (\d+)", props)
        dex = get_val(r"Dexterity Bonus (\d+)", props)
        intel = get_val(r"Intelligence Bonus (\d+)", props)

        # Combat & Casting
        hci = get_val(r"Hit Chance Increase (\d+)%?", props)
        dci = get_val(r"Defense Chance Increase (\d+)%?", props)
        di = get_val(r"Damage Increase (\d+)%?", props)
        ssi = get_val(r"Swing Speed Increase (\d+)%?", props)
        fc = get_val(r"Faster Casting (\d+)", props)
        fcr = get_val(r"Faster Cast Recovery (\d+)", props)
        lmc = get_val(r"Lower Mana Cost (\d+)%?", props)
        lrc = get_val(r"Lower Reagent Cost (\d+)%?", props)

        # Leech & Weapon Specifics
        hml = get_val(r"Hit Mana Leech (\d+)%?", props)
        hll = get_val(r"Hit Life Leech (\d+)%?", props)
        hsl = get_val(r"Hit Stamina Leech (\d+)%?", props)
        sc = "Yes" if "spell channeling" in props.lower() else "No"

        slayer_m = re.search(r"(\w+ Slayer)", props, re.IGNORECASE)
        slayer = slayer_m.group(1) if slayer_m else "None"

        # Armor & Skills
        mage_armor = "Yes" if "mage armor" in props.lower() else "No"

        skill_matches = re.findall(r"([A-Za-z\s]+)\s*\+(\d+)", props)
        skills = []
        excluded_terms = [
            "hit chance increase", "defense chance increase", "damage increase",
            "swing speed increase", "dexterity bonus", "intelligence bonus",
            "strength bonus", "mana increase", "mana regeneration",
            "stamina increase", "stamina regeneration", "hit point increase",
            "hit point regeneration", "lower mana cost", "lower reagent cost",
            "physical resist", "fire resist", "cold resist", "poison resist",
            "energy resist", "faster cast recovery", "faster casting"
        ]

        for s_name, s_val in skill_matches:
            s_clean = s_name.strip()
            if not any(sw in s_clean.lower() for sw in excluded_terms):
                skills.append(f"{s_clean} +{s_val}")
        skill_str = "; ".join(skills) if skills else "None"

        # Raw Tooltip String
        clean_raw = " | ".join([line.strip() for line in props.splitlines() if line.strip()])

        # Row elements matched strictly to HEADERS order
        rows.append([
            clean_raw,
            path_name,
            name_line,
            flag_str,
            # Resists
            phys,
            fire,
            cold,
            pois,
            nrgy,
            # Stats & Pools
            mana_inc,
            mr,
            stam_inc,
            sr,
            hp_inc,
            hpr,
            str_bonus,
            dex,
            intel,
            # Combat & Casting
            hci,
            dci,
            di,
            ssi,
            fc,
            fcr,
            lmc,
            lrc,
            # Leech & Weapon Specifics
            hml,
            hll,
            hsl,
            sc,
            slayer,
            # Armor & Skills
            mage_armor,
            skill_str,
            # Far Right Serial
            hex(item.Serial)
        ])

# --- Step 3: Run Recursive Scan ---
API.SysMsg(f"Scanning {len(root_containers)} root containers and all sub-bags...", 88)

for c_idx, root_serial in enumerate(root_containers, start=1):
    if API.StopRequested:
        break
    scan_container(root_serial, f"Chest #{c_idx}")

# --- Step 4: Write Out CSV (With 1000-Row Buffer Totals on Line 2) ---
try:
    non_numeric = {
        "All Properties", "Location Path", "Item Name", "Durability Tag", 
        "Spell Channeling", "Slayer", "Mage Armor", "Skills", "Serial"
    }
    totals_row = []

    for col_idx, col_name in enumerate(HEADERS):
        if col_name == "All Properties":
            totals_row.append("Totals")
        elif col_name in non_numeric:
            totals_row.append("")
        else:
            col_letter = get_col_letter(col_idx)
            # Standard bounded range that imports cleanly into Sheets without manual edits
            totals_row.append(f"=SUM({col_letter}3:{col_letter}1000)")

    with open(csv_path, "w", encoding="utf-8") as f:
        # Line 1: Headers
        f.write(",".join(f'"{h}"' for h in HEADERS) + "\n")
        # Line 2: Totals Row with =SUM formulas up to row 1000
        f.write(",".join(f'"{c}"' for c in totals_row) + "\n")
        # Lines 3+: Scanned Items
        for row in rows:
            escaped = [f'"{str(col).replace(chr(34), chr(34)+chr(34))}"' for col in row]
            f.write(",".join(escaped) + "\n")

    out_file = os.path.basename(csv_path)
    API.SysMsg(f"Done! {len(rows)} items exported with buffer Totals.", 68)
    API.SysMsg(f"Saved to: {out_file}", 88)
except Exception as e:
    API.SysMsg(f"Error saving CSV: {str(e)}", 32)
