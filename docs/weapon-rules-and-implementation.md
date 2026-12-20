# Dragheart Weapon: verified partial implementation

Source: Duel Masters Comprehensive Game Rules Ver.1.55 (updated 2026-12-18), sections 305.1-305.3, 703.4m, and 807.4b.

## Official behavior
- Only Dragheart Weapons currently exist; they enter the battle zone only through an effect that puts a Dragheart into the battle zone (305.1).
- A Weapon can be equipped to a creature (305.2).
- Its phase is independent of the equipped creature phase (305.2a).
- A Weapon cannot exist alone in the battle zone (305.3). Rule 703.4m sends a single Weapon in the battle zone to the graveyard as a state-based action; because it is a Dragheart, rule 807.4b immediately returns it to the owner Super Dimension Zone when placed in a zone other than the battle zone.

## Implemented
- WeaponAttachment records the physical Weapon-to-creature relationship.
- GameState structural validation rejects missing endpoints, self-attachment, and one Weapon attached to multiple creatures.
- attach_dragheart_weapon records an attachment only after the caller explicitly confirms Dragheart entry authorization and host creature status. It verifies single-face card definitions and battle-zone locations. It does not change Weapon phase when the host is tapped.
- Catalog section 305 remains NOT_IMPLEMENTED because actual Dragheart entry, Dragonbreak/Dragon Escape face changes, replacement effects, state-based processing, and host departure integration are incomplete.

## Deliberately not inferred
The generic state cannot identify the active face of a multi-face Dragheart. Such cases return UNKNOWN. This action does not resolve Dragonbreak, Dragon Escape, host departure, or the intermediate single-Weapon state-based action. These require explicit event ordering and replacement-effect checks.
