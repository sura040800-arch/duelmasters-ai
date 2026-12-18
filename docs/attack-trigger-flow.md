# Attack-trigger ordering

Based on Comprehensive Game Rules Ver.1.54, 506.3a-e.

1. Verify the attacker's characteristics at the exact moment it is designated as an attacker (506.3a). Later characteristic changes do not retroactively create these triggers.
2. Turn player declares all optional triggered abilities requiring a use declaration (506.3b).
3. Resolve the turn player's waiting effects in their chosen order (506.3c).
4. Non-turn player declares optional triggered abilities that are usable at this point, including abilities whose conditions were not met at the original attacker-designation moment but are met now (506.3d).
5. Resolve the non-turn player's waiting effects in their chosen order (506.3e). If a turn-player effect triggers during one of these resolutions, finish the current effect, resolve the turn-player effect, then resume the non-turn-player queue.

This module orders caller-identified effects only. It does not detect triggers, evaluate card text, determine hidden-zone legality, or execute effects. The caller must supply verified declaration-time snapshot facts and current non-turn-player eligibility. Unknown facts must not be guessed.
