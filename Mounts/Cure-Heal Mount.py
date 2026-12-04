 import API

# Add all your pet serials to this list (Herbie, Sid, Shadow, etc.)
PET_SERIALS = [
    0x26f31,  # Herbie
    0x000F5EB0,  # Vicious
    0x00000,  # Replace with Pet's serial
]

# Find whichever pet from your list is currently unpacked and within 10 tiles
active_pet = None
for serial in PET_SERIALS:
    pet = API.FindMobile(serial)
    if pet and not getattr(pet, "IsDead", False) and getattr(pet, "Distance", 99) <= 10:
        active_pet = pet
        break

if active_pet:
    is_poisoned = getattr(active_pet, "IsPoisoned", False)
    hits = getattr(active_pet, "Hits", 0)
    hits_max = getattr(active_pet, "HitsMax", 0)
    distance = getattr(active_pet, "Distance", 99)

    # 1. Priority: Cure if poisoned (10-tile range)
    if is_poisoned:
        API.CastSpell("Cleanse by Fire")
        if API.WaitForTarget(timeout=2000):
            API.Target(active_pet.Serial)

    # 2. Otherwise: Heal if missing HP (Close Wounds has a 2-tile range)
    elif hits_max > 0 and hits < hits_max:
        if distance <= 2:
            API.CastSpell("Close Wounds")
            if API.WaitForTarget(timeout=2000):
                API.Target(active_pet.Serial)
        else:
            API.SysMsg("Pet is too far for Close Wounds (must be within 2 tiles)!", 32)

    else:
        API.SysMsg("Pet is at full health and not poisoned.", 68)
else:
    API.SysMsg("No active pet from your list found in range!", 32)