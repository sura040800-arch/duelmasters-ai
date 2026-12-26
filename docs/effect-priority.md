# Waiting-effect priority

Based on Comprehensive Game Rules Ver.1.55, 101.4-101.4c.

- Already-detected S-Trigger timing effects (including S-Back, G-Strike, and Sabaki Z under 101.4b) are selected before other waiting effects.
- Among simultaneous shield-trigger effects, the turn player's effects are selected first, then the non-turn player's effects.
- After shield-trigger effects, the turn player chooses among their remaining effects; only after those are exhausted can the non-turn player choose theirs.
- The player may choose any effect within the currently eligible tier.
- An effect already resolving is never interrupted. Newly detected effects wait until it completes; if a turn-player effect appears while a non-turn-player effect resolves, the turn-player tier becomes eligible immediately afterward (101.4c).

This is a scheduling gate for caller-verified waiting effects only. It does not discover triggers, identify effect controllers, classify card text, or execute effects. Missing or unverified identity/controller/type data must remain UNKNOWN. It is not yet wired into the complete game event/effect execution pipeline.

Official source: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf (Ver.1.55, updated 2026-12-18).
