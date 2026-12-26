"""Färdiga profiler byggda på genomgången av de 91 mod.io-paketen (2026-12-26).

Paketlistorna är mod.io-paketens ID:n. Profilerna skapas en gång i
user_data/profiles/ och är därefter vanliga profilfiler som går att ändra.
"""

from __future__ import annotations

from .models import MANUAL_PREFIX
from .profiles import Profile, ProfileStore
from .state import StateStore

# Kärnan: Spice It Up QoL, Jakobs städer/visuella, Kurila Large Fishery,
# Community Patch och användarens egen lokala mod No Snow and Rain.
CORE_PACKAGES: tuple[int, ...] = (
    3211314,  # Bigger Harbour [Spice It Up]
    3309812,  # Warehouse Loading Ramps (x2)
    3211476,  # Ship Capacity [Spice It Up]
    3229975,  # Nate's Windmill (Jakob)
    3442944,  # Large Fishery (Kurila)
    3229836,  # City Variations
    3210445,  # Harborlife [Spice it Up]
    3211479,  # Warehouse Storage [Spice It Up]
    3230024,  # Streets and Railways (Jakob)
    3285922,  # Zoom Out/In Further (Serp)
    3225666,  # Low Transfer Times
    3229497,  # Free Farmfield Placement (Taludas)
    3310882,  # Huge Oil Depot
    3307907,  # Old World Cathedral
    3211624,  # Electric Lighting [Spice It Up]
    3210573,  # Enbesan Commuter Pier [Spice It Up]
    3323448,  # Grand Monuments
    3210578,  # NW Commuter Pier [Spice It Up]
    3210581,  # Commuter Pier at Workers [Spice It Up]
    3551833,  # City Hall
    4285559,  # Downtown (Lion053)
    3266099,  # Build on the Water
    2816085,  # Diagonal Residences (Jakob)
    3323329,  # Post Offices
    3446933,  # The Queen's Clocktower
    3229818,  # Compact Menus (Jakob)
    5121313,  # [Fix] Community Patch
    3211326,  # Bigger Oil Pump Radius [Spice It Up] (nedladdad 2026-12-26)
)

OPTIONAL_PACKAGES: tuple[int, ...] = (
    3226455,  # River Slots OW/NW (Taludas)
    3226434,  # Riverslot Buildings OW/NW (Taludas)
    3225680,  # More water for Enbesa
    3229069,  # Improved Trader Contracts
    3229958,  # Biogas Production (Jakob)
    3278505,  # New World Tourism
    3293951,  # New Docklands (Kurila)
    3210563,  # Cargostorage [Spice it Up]
    3210534,  # AI Shipyard [Spice it Up]
    3210520,  # Active Trader Nate [Spice it Up]
    3211439,  # Oil Pier [Spice It Up]
    3279002,  # Enbesa Quest Skip
    3313662,  # Street Trees and Mediterranean Foliage
    3313638,  # Diagonal Road and Paving Edges
    3323430,  # Cathedral of Commerce (Bank Skin)
    3210609,  # Enbesa Traders [Spice It Up]
    3389390,  # [Skin Pack] Old Town Extended
    3211382,  # Large Tourism Ship [Spice It Up]
    3323474,  # Pellets Powerplant [Green Energy]
    3446978,  # Bourse - Stock Exchange
    3211656,  # Ornamental Docklands [Spice It Up]
    3211444,  # Passage Charts [Spice It Up]
    3211599,  # Construction Sites [Spice It Up]
    3277105,  # Picturesque City
    3401569,  # [Building] Huge Oil Depot (Water)
    3279565,  # Quay Streets for Enbesa and Arctic
    3279192,  # Industrial Ornaments
    3211641,  # Freely Buildable Music Pavilion [Spice It Up]
    3714106,  # AI not asking for alliances
    3609100,  # Imperio Shipyard (Finchen)
    # Nedladdade 2026-12-26, ej i den ursprungliga genomgången av 91 paket:
    3272935,  # The perfect specialists and items pack
)

# 21 Legendary Items (3278440) lämnas utanför: rena fuskgrejer, som övriga cheat-mods.

# Tunga/komplexa mods som får vänta tills en egen profil har testats.
ON_HOLD_PACKAGES: tuple[int, ...] = (
    3227009,  # Industrial Cities (Jakob)
    3229897,  # New World Cities (Jakob)
    3291233,  # Industrial Low Tier Production (Kurila)
    3031538,  # Extended Agriculture Modules (Kurila)
    3226552,  # The Wholesome Hacienda Overhaul (Taludas)
    3399024,  # [Skinpack] London Suburbs
)

MANUAL_CORE: tuple[str, ...] = (MANUAL_PREFIX + "[Misc] No Snow and Rain",)


def _keys(packages: tuple[int, ...]) -> list[str]:
    return [str(package_id) for package_id in packages]


def default_profiles() -> list[Profile]:
    return [
        Profile(
            slug="core",
            title="CORE – kärnan",
            description=(
                "Kärnmods för varje spel: Spice It Up QoL, Jakobs städer och visuella mods, "
                "Kurila Large Fishery, Community Patch och No Snow and Rain. 28 paket + din lokala mod."
            ),
            base="none",
            packages=_keys(CORE_PACKAGES) + list(MANUAL_CORE),
        ),
        Profile(
            slug="core-optional",
            title="CORE + OPTIONAL",
            description=(
                "Kärnan plus valfria mods (floder, ornament, skepp, kartor, specialister). "
                "59 paket + din lokala mod."
            ),
            base="none",
            packages=_keys(CORE_PACKAGES) + _keys(OPTIONAL_PACKAGES) + list(MANUAL_CORE),
        ),
        Profile(
            slug="all",
            title="Alla mods",
            description="Allt som är installerat, även tunga och nedstängda mods. Utgångsläget innan du väljer.",
            base="all",
            packages=[],
        ),
        Profile(
            slug="vanilla",
            title="Vanilla (inga mods)",
            description="Alla mods avstängda. Bra för att testa om ett fel beror på mods.",
            base="none",
            packages=[],
        ),
    ]


def ensure_profiles(store: ProfileStore, state: StateStore) -> None:
    """Skapar standardprofilerna en gång, om inga profiler finns än."""
    current = state.load()
    if current.get("builtinsSeeded") and store.list():
        return
    for profile in default_profiles():
        if not store.exists(profile.slug):
            store.save(profile)
    current["builtinsSeeded"] = True
    state.save(current)
