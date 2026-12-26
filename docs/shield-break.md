# Shield-break flow

Based on Comprehensive Game Rules Ver.1.55 (last updated 2026-12-18), 101.4, 509.1-509.5, and 603.2-603.3.

- If the attack target is unchanged and the defending player has no shields, record the direct-attack win condition.
- Otherwise, determine the breaker ability and number, then choose distinct shields. The initial shield count limits the selection; shields added later are not added to this break.
- Resolve all detected "before breaking" triggers before breaking the selected shields.
- Break the already-selected shields simultaneously.
- Declare applicable shield abilities (S-Trigger, G-Strike, S-Back); after the shields move to hand, declare Sabaki Z where applicable.
- Resolve the declared shield abilities in the order chosen by the player (509.5e). If the complete declaration scan finds no S-Trigger, S-Back, G-Strike, or Sabaki Z ability to resolve, the shield-break flow completes instead of entering an unresolvable empty resolution phase.

This is a sequencing gate only. It does not infer breaker abilities, discover pre-break triggers, determine replacement effects, move shield cards, or execute shield abilities. All card-specific facts and choices must be independently verified. The exact 101.4 priority rules must govern shield-trigger resolution; this module currently records the chosen sequence but does not enforce all priority/preemption rules. Official source: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf (Ver.1.55, 2026-12-18).
