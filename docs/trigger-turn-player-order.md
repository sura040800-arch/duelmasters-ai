# Trigger queue turn-player ordering

## Scope

Adds an explicit 603.3 declaration gate to the existing immutable
`TriggerQueue`. When several triggered abilities are pending, the turn
player's pending abilities are offered first. The turn player chooses among
their own eligible abilities; after those are resolved, pending abilities
controlled by the non-turn player become eligible.

The queue blocks a new declaration while another trigger is already declared
and awaiting resolution. Unknown controllers or invalid player identities
return UNKNOWN without changing the queue.

## Official basis

- Duel Masters Comprehensive Rules Ver.1.55, rule 603.3:
  pending triggered effects are processed starting with the turn player's.
- Official current rules page: https://dm.takaratomy.co.jp/rule/rulechange/
- Official Ver.1.55 PDF: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf

## Safety boundary

This adds ordering and declaration eligibility only. It does not discover
trigger conditions, interpret card text, make choices for the player, resolve
effects, or implement optional/mandatory ability-specific declarations under
other rules. Those remain explicit separate operations.
