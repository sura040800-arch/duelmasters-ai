# Trigger-time icon ability snapshots

Official basis: Duel Masters Comprehensive Game Rules Ver.1.55, rule 603.3a.
Official rules page: https://dm.takaratomy.co.jp/rule/rulechange/
Official PDF: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf

When a triggered ability specifies that following icon abilities are used, rule
603.3a requires the icon ability contents to become pending together with the
triggered ability at the moment it triggers.

## Implemented

- `IconAbilitySnapshot` stores the verified icon identifier, source physical
  card instance, and exact printed ability text as immutable data.
- `BattleZoneEntryTriggerCandidate` can declare that icon abilities are
  required and provide the caller-verified trigger-time snapshot.
- A required but unverified or empty snapshot fails closed; no pending trigger
  is added.
- The snapshot is retained when the trigger is declared and marked resolved.
- Icon identifiers are scoped to their source card: identical local IDs on
  different source cards remain distinct, while duplicates on one source are
  rejected.

## Deliberate limits

This is snapshot storage and lifecycle preservation only. It does not parse
printed text, decide which icons are eligible, select icons for the player,
or execute their effects. The caller must verify the icon selection and exact
text at trigger time. Unknown icon information remains UNKNOWN rather than
being guessed.
