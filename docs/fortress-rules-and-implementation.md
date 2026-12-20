# Dragheart Fortress: verified partial implementation

Source: Duel Masters Comprehensive Game Rules Ver.1.55 (updated 2026-12-18), sections 306.1-306.3 and 807.1-807.4.

## Official behavior
- Currently existing Fortresses are Dragheart Fortresses and enter the battle zone only through an effect that puts a Dragheart into the battle zone (306.1).
- A Fortress may exist alone in the battle zone (306.2).
- Its upright/untapped position is sideways (306.3).
- Dragheart faces have separate characteristics; only the currently face-up face supplies characteristics for a rules check (807.2-807.3).

## Implemented
- CardInstance.physical_orientation records vertical, horizontal, or inverted physical orientation independently from its logical tapped flag.
- CardInstance.current_face_id records the active face when a physical multi-face card is in play. A single-face definition can be resolved without an explicit face ID; a multi-face Dragheart without a valid current face returns UNKNOWN.
- deploy_dragheart_fortress requires explicit confirmation of the Dragheart entry authorization, verifies the currently active face is a Fortress, and then moves it to the battle zone as untapped and horizontally oriented.
- A Fortress can remain alone in the battle zone; no creature attachment is required.
- The shared Dragonbreak action supports verified Fortress-to-Creature face changes under 807.1a and preserves logical phase.
- Dragon Escape (807.1b) supports a verified Creature-to-lower-cost Fortress replacement. Weapons attached to that Creature are detached and remain in the battle zone pending their own state-based action.
- Rule 306 remains NOT_IMPLEMENTED because the general Dragheart entry procedure, Dragon Escape replacement, replacement effects, and full zone/trigger integration are not complete.

## Fail-closed boundaries
The action reads the active face from CardInstance.current_face_id; it does not guess the face from card identity or printed text. The separate caller confirmation remains required for the entry authorization. It does not resolve Dragonbreak, Dragon Escape, or the card-specific effect authorizing deployment.