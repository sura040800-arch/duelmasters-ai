# Turn-start trigger ordering

This helper is intentionally limited to the turn-start step under Comprehensive Game Rules Ver.1.54, rule 501.2.

It requires the turn player to declare and resolve their pending turn-start abilities before the non-turn player's pending turn-start abilities. The turn player may choose the order among their own pending abilities. Only one ability may be declared at a time; the caller must record its resolution before declaring the next.

The helper does not detect abilities, interpret optional-use conditions, execute effects, or apply the ordering rules for attack, shield-break, end-step, or other trigger windows. Those require separate rule-specific implementations. Unknown or inconsistent player/trigger facts stop processing.
