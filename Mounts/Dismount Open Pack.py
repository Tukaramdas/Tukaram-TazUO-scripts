import API
import time

# Add all your pack pets' BACKPACK serials here. This works for all characters on the account.
PET_BACKPACKS = [
    0x456f9876,  # Herbie's backpack
    0x456c123b,  # George's Backpack
    0x00000,  # Replace with mount's serial
]

# 1. Dismount
API.Dismount()
time.sleep(0.35)

# 2. Check if the pet owning each backpack is within 2 tiles and open it
opened = False
for pack_serial in PET_BACKPACKS:
    pack = API.FindItem(pack_serial)
    if pack:
        owner_serial = getattr(pack, "RootContainer", 0)
        owner = API.FindMobile(owner_serial) if owner_serial else None
        
        if owner and getattr(owner, "Distance", 99) <= 2:
            API.UseObject(pack_serial)
            opened = True
            break

if not opened:
    API.SysMsg("No pack pet found within 2 tiles!", 32)