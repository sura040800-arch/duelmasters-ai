# Pending trigger lifecycle transitions

Official basis: Comprehensive Game Rules Ver.1.55, 501.2 and 603.3a.

A pending triggered ability may move through the lifecycle statuses PENDING,
DECLARED, and RESOLVED. A status change must not discard evidence captured
when the trigger occurred. In particular, icon ability text selected at the
trigger event must remain available after declaration and until resolution
finishes.

`PendingTrigger.with_status()` is the single immutable transition helper.
It carries the complete trigger identity and the tuple of
`IconAbilitySnapshot` values forward. TriggerQueue and the turn-start
declaration path use it rather than reconstructing partial records.

This does not parse card text, determine which icons are eligible, choose
icons for a player, or execute icon effects. Those facts remain caller-verified.
