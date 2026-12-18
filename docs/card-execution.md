# Card execution lifecycle

Based on official Comprehensive Game Rules Ver.1.54, 601.1a–601.1g.

The implementation models only the ordered lifecycle:
1. Declare execution and lock the selected cost-effect choices; reject prohibited plays and unpayable alternative costs (601.1a–b).
2. Put the declared card into the modeled held state (601.1b). For a card being executed from the mana zone, that held card itself may be tapped to pay its mana cost and civilization (601.1c).
3. Verify civilization payment before determining the final numeric cost (601.1d–e).
4. Record the final cost only when all relevant modifiers have been checked (601.1e).
5. Verify mana payment and any required pre-execution actions (601.1f).
6. Advance to the immediate execution boundary after payment (601.1g).

Every check that depends on card text, continuous effects, replacement effects, or actual game conditions is supplied as a verified fact by the caller. If that fact is unavailable, the result is UNKNOWN; this module does not infer it.

This is a lifecycle coordinator, not a full card resolver. It does not discover applicable effects, calculate modifiers, move cards between zones, resolve summons/spells/abilities, or implement all special payment rules. The execution coordinator now requires the executing mana-zone card instance to appear in the verified set of cards tapped for payment (601.1c). The mana payment function can supply this list through its paid_card_ids result. Do not treat this module alone as a complete legal-play engine.
