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
- CardInstance.current_face_id records the active face for a multi-face card. attach_dragheart_weapon checks that the active Weapon face and active host Creature face are both identified before recording the attachment. A missing or invalid active face returns UNKNOWN. It does not change Weapon phase when the host is tapped.
- transform_dragheart_by_dragonbreak applies a verified 807.1a transition from Weapon/Fortress to Creature. It preserves logical phase and adjusts the physical orientation to the Creature face; an untapped Weapon becoming an untapped Creature is not recorded as an untap event.
- Dragon Escape (807.1b) can flip a Creature to a lower-cost Weapon face only with a verified Creature host. The Weapon is recorded as attached to that host; its phase is independent of the host.
- Catalog section 305 remains NOT_IMPLEMENTED because actual Dragheart entry, Dragon Escape replacement, replacement-effect ordering, state-based processing, and full host departure integration are incomplete.

## Deliberately not inferred
The generic state does not infer the active face. Multi-face cards return `UNKNOWN` until CardInstance.current_face_id identifies a face that exists in the official card definition. The active face is then checked against the required Weapon/Creature type. Dragonbreak and Dragon Escape are separate explicit actions; neither is inferred from generic movement. The orphan processing path requires explicit confirmation of host departure, the single-Weapon condition, and the absence of relevant replacement effects. Trigger resolution after the graveyard event remains external.


## Simultaneous state-based processing

Rule 703.3 requires all currently applicable state-based actions found by a check to be processed simultaneously as one event, followed by another check. Therefore, multiple orphaned Weapons must not be resolved as independent sequential SBA checks. `resolve_orphaned_weapons_batch` provides a guarded batch transition for a complete caller-supplied set. It fails closed if verification or graveyard replacement checks are missing. The function does not itself enumerate all game-wide SBAs or establish that the caller's list is complete.
