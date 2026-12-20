# Dragheart Fortress: verified partial implementation

Source: Duel Masters Comprehensive Game Rules Ver.1.55 (updated 2026-12-18), sections 306.1-306.3 and 807.1-807.4.

## Official behavior
- Currently existing Fortresses are Dragheart Fortresses and enter the battle zone only through an effect that puts a Dragheart into the battle zone (306.1).
- A Fortress may exist alone in the battle zone (306.2).
- Its upright/untapped position is sideways (306.3).
- Dragheart faces have separate characteristics; only the currently face-up face supplies characteristics for a rules check (807.2-807.3).

## Implemented
- CardInstance.physical_orientation records vertical, horizontal, or inverted physical orientation independently from its logical tapped flag.
- deploy_dragheart_fortress requires explicit confirmation of the Dragheart entry authorization and the Fortress face, verifies the card definition and owner Super Dimension Zone, then moves it to the battle zone as untapped and horizontally oriented.
- A Fortress can remain alone in the battle zone; no creature attachment is required.
- Rule 306 remains NOT_IMPLEMENTED because the general Dragheart entry procedure, face changes (Dragonbreak/Dragon Escape), replacement effects, and full zone/trigger integration are not complete.

## Fail-closed boundaries
This action does not infer the active face from a multi-face definition. The caller must explicitly verify that the Fortress face is the one being deployed. It does not resolve Dragonbreak, Dragon Escape, or the card-specific effect authorizing deployment.