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
Dragon Escape is not Dragonbreak. It is a replacement effect: when a Dragheart Creature would leave the battle zone, an eligible card may instead turn to its lower-cost face. It must be resolved in the replacement-effect window, not as an ordinary face-change action.

This repository does not yet implement Dragon Escape. The caller must not use the Dragonbreak function to process it. A future implementation must verify the would-leave event, the card-specific Dragon Escape ability and conditions, replacement ordering, destination face and cost comparison, and any resulting attached-Weapon state-based actions.

## Official ruling that constrains future work

Official Q&A 48118 asks about a Weapon attached to a Dragheart Creature that uses Dragon Escape and becomes a Fortress. The ruling says the attached Weapon is put into the graveyard by a state-based action when its host becomes a non-Creature Fortress, then returns to the Super Dimension Zone. This sequence must be handled as a separate subsequent state-based action, not silently folded into the replacement effect.

## Implementation boundary

- Dragonbreak: partial, explicit verified transition implemented and tested.
- Dragon Escape: not implemented; must return UNKNOWN until its replacement window and resulting state-based actions are modeled.
- General Dragheart entry, card-specific ability condition evaluation, full replacement-effect ordering, and trigger integration remain incomplete.
