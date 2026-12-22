# Attack cancellation when a Tamaseed/Creature stops being a creature

## Official source

- Official Q&A 49938: https://dm.takaratomy.co.jp/rule/qa/49938/
- Comprehensive Game Rules Ver.1.55, attack processing: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf

The official answer says that when a Tamaseed/Creature attacks and becomes a Tamaseed that is not a creature at any point during that attack, the attack is cancelled. It does not resume if the card later meets the condition to become a creature again. Effects already waiting at the moment of cancellation resolve before moving to the attack-end step.

## Implemented gate

`AttackContinuation` records the already-declared attack and enforces these transitions:

1. While the verified attacker remains a creature, the attack remains in progress.
2. Once a verified observation says it is no longer a creature, the attack enters `CANCELLED_WAITING_EFFECTS`.
3. A later observation that it is a creature again cannot resume the same attack.
4. The state cannot move to `ATTACK_END` until all effects waiting at cancellation have been confirmed resolved.
5. The attack becomes `COMPLETE` only after the caller confirms the attack-end step has resolved.

## Deliberate boundary

This module does not derive card characteristics, monitor zones, detect triggers, or execute effects. The caller must supply verified characteristic observations and effect-resolution completion. Missing or malformed facts return UNKNOWN and leave state unchanged. This is a narrow sequencing implementation of Q&A 49938, not a general implementation of every attack-cancellation rule.
