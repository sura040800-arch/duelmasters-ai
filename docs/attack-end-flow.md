# Attack-end step

Based on Comprehensive Game Rules Ver.1.54, 510.1-510.2.

1. Collect every ability that triggers "at the end of the attack" (510.1).
2. Resolve turn-player effects first, then non-turn-player effects.
3. If a turn-player effect is triggered while resolving non-turn-player effects, finish the current effect and prioritize the turn-player effect before resuming.
4. Only after all attack-end triggers have resolved, expire effects lasting "during the attack" or "during the block" (510.2).

This is a sequencing gate. It does not discover triggers, parse card text, execute effects, or remove effect objects from game state. The caller must verify discovery and actual expiration.
