# Dragheart face transitions: Dragonbreak and Dragon Escape

## Official source baseline

- Comprehensive Game Rules Ver.1.55, updated 2026-12-18: section 807.1a-807.4b.
- Official rules PDF: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf
- Official Q&A 48118: https://dm.takaratomy.co.jp/rule/qa/48118/

## Separate mechanics

### Dragonbreak (807.1a)
A Dragheart Creature can turn face-up by Dragonbreaking from its Weapon or Fortress face. The card's phase does not change. The implementation function `transform_dragheart_by_dragonbreak` changes only the active face identity and preserves both `tapped` and `physical_orientation`. It requires the caller to confirm that the card-specific Dragonbreak condition and resolution have already been verified; this module does not interpret arbitrary printed text or decide when Dragonbreak triggers.

When the physical card was an attached Weapon, transforming that same card into a Creature ends its Weapon attachment relationship. The action removes that relationship. The card remains in the battle zone as the same physical card.

### Dragon Escape (807.1b)
Dragon Escape is not Dragonbreak. It is a replacement effect: when a Dragheart Creature would leave the battle zone, it instead turns to a lower-cost face. It must be resolved in the replacement-effect window, not as an ordinary face-change action.

- `apply_dragon_escape_replacement` remains the guarded face-transition primitive. `resolve_dragon_escape_in_window` now connects it to the shared `ReplacementWindow`: it checks the exact event subject, candidate source, and 101.5b selectable priority, then commits the replacement-window state only if the face transition succeeds. The caller must register the Dragon Escape candidate only after verifying its card-specific applicability. If the Creature had attached Weapons, the adapter derives those exact orphaned Weapon IDs from the pre-transition state and runs their batch 703.3/703.4m/807.4b processing before committing either the new game state or replacement window. The adapter requires explicit verification of the SBA condition and all graveyard replacement checks; missing facts or a replacement that needs separate handling cause the entire operation to fail closed without committing the face flip.
- It checks that the destination face has a strictly lower printed cost and that the current face is a Creature.
- A Fortress face remains in the battle zone. Weapons attached to the Creature are detached and remain in the battle zone for their own state-based action; they are not silently moved by the replacement function.
- A Weapon face requires a separately verified Creature host. It is attached to that host and uses the Weapon phase rules.
- If the event was already replaced, the function returns UNKNOWN; one event cannot receive a second replacement (101.5).
- The window adapter does not discover arbitrary card-text applicability or automatically register competing effects. All applicable candidates must first be registered with verified references; the shared window enforces the turn-player priority and same-controller choice rules.

Dragon Escape is implemented as a guarded partial action, not a complete card-text or replacement-effect engine.

## Official ruling that constrains future work

Official Q&A 48118 asks about a Weapon attached to a Dragheart Creature that uses Dragon Escape and becomes a Fortress. The ruling says the attached Weapon is put into the graveyard by a state-based action when its host becomes a non-Creature Fortress, then returns to the Super Dimension Zone. This sequence must be handled as a separate subsequent state-based action, not silently folded into the replacement effect.

## Implementation boundary

- Dragonbreak: partial, explicit verified transition implemented and tested. It preserves logical phase under 807.1a.
- Dragon Escape: guarded replacement action plus shared replacement-window adapter implemented and tested. The caller must still verify the event, card-specific ability condition, and complete set of applicable replacement candidates.
- Attached Weapons detached by Dragon Escape are automatically passed to the guarded batch resolver in the window adapter. The batch handles only the exact orphaned Weapon set and requires explicit condition/replacement checks; game-wide SBA discovery, other SBA classes, and trigger integration remain external.
- General Dragheart entry, automatic card-text interpretation, and full replacement-effect ordering remain incomplete.
