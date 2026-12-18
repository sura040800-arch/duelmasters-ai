# Block-trigger ordering

Based on Comprehensive Game Rules Ver.1.54, 507.3d-g.

1. Turn player declares all optional triggered abilities that require a use declaration.
2. Resolve the turn player's waiting effects in the order chosen by that player.
3. Non-turn player declares optional triggered abilities requiring a use declaration.
4. Resolve the non-turn player's waiting effects in the order chosen by that player.
5. If a turn-player effect triggers during step 4, finish the current non-turn-player effect, resolve the turn-player effect(s), then return to the non-turn-player queue.

This module only manages ordering of caller-identified effects. It does not detect triggers, decide optional choices, execute card text, or infer that a trigger occurred. Characteristic snapshots and the blocked/unblocked trigger conditions in 507.3a-c must be evaluated by a separate verified rules layer.
