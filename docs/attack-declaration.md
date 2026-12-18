# Attack declaration flow

Based on the official Comprehensive Game Rules Ver.1.54, rules 506.1-506.2.

- The turn player may select one eligible attacker at a time.
- Verified mandatory attackers cannot be skipped; their order is chosen by the turn player.
- The selected attacker is tapped before it becomes the attacker, then its target (player or tapped creature) is recorded.
- If no attacker is declared, the remaining attack substeps are skipped.
- A subsequent attack declaration waits until the previous attack declaration's triggers have resolved.

This is a sequencing gate only. The caller must verify summoning sickness, attack restrictions, mandatory attack conditions, target legality, and the actual tap operation. It does not discover card abilities, calculate legality, execute triggers, or mutate game state. Attack-trigger ordering under 506.3 and later attack substeps remain separate.
