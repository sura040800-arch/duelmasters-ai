# Battle resolution flow

Based on the official Comprehensive Game Rules Ver.1.54, rule 701.13a-e.

The flow enforces this sequence:

1. Resolve all "when battling" abilities before comparing power.
2. Compare verified current power after battle-result modifiers have been checked. Higher power wins; equal or lower power loses, so equal power means both creatures lose.
3. Confirm the losing creature(s)' destruction or replacement handling.
4. Detect and resolve all abilities triggered by the battle result, including further triggers created during those resolutions.
5. End the battle and end "during the battle" effects.
6. Detect and resolve "after the battle" abilities.

This is only a sequencing gate. It does not calculate continuous power modifiers, execute card text, detect triggers, destroy or move cards, or apply replacement effects. The caller must provide verified facts. Effect-generated battles must remain inside the resolving effect and must not release older waiting effects until the battle and its resulting abilities finish (701.13e).
