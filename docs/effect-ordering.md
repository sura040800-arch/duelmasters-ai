# Simultaneous effect ordering

Implemented as a queue policy from Comprehensive Game Rules Ver.1.54, 101.4–101.4g.

- S-Trigger effects are prioritized over other simultaneous effects.
- S-Back, G-Strike, and Sabaki Z are treated at the same timing as S-Trigger.
- Within the special shield-effect batch, the turn player is handled before the non-turn player.
- Remaining effects are handled with the turn player's effects first; the player chooses among their eligible effects.
- A newly waiting S-Trigger/S-Back/G-Strike/Sabaki Z effect preempts older waiting effects of that group (101.4g).
- An effect already being resolved must finish before another queued effect can be declared.

This module only orders caller-identified effects. It does not detect triggers, reveal shield contents, decide whether an ability actually triggered, execute effects, or model the detailed shield-declaration procedure. The caller must provide verified effect class and controller. Other timing windows may require additional rules and must not be inferred from this generic queue.
