# Turn-start trigger eligibility and ordering

This helper is scoped to the turn-start step under Comprehensive Game Rules Ver.1.55, rules 501.2–501.2a.

Before adding a possible trigger to the pending queue, collect_eligible_turn_start_triggers requires complete detection and explicit evidence about whether its source card entered a zone where that ability triggers during the current turn-start step. Under 501.2a, such an ability does not trigger until the next turn-start step and is excluded from the current queue. Missing timing evidence fails closed.

After eligibility filtering, the turn player must declare and resolve their pending turn-start abilities before the non-turn player's pending turn-start abilities. The turn player may choose the order among their own pending abilities. Only one ability may be declared at a time; the caller must record its resolution before declaring the next.

TurnStartFlow.collect_turn_start_triggers also requires the caller to confirm that 501.2a eligibility was checked before supplying the count. These helpers do not detect card abilities or zone changes, interpret optional-use conditions, execute effects, or apply ordering rules for other trigger windows. Those remain separate, unimplemented responsibilities; unknown facts stop processing.
