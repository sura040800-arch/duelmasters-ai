# Verified replacement outcome application

The apply_verified_zone_replacement function is a deliberately narrow commit layer for one already-verified replacement outcome.

It supports only:
- move: move the exact physical card to a caller-verified destination zone.
- retain: leave the exact physical card in its current zone when the official replacement outcome says it stays there.

The function verifies that the replacement is eligible in the shared ReplacementWindow, that the event subject and physical card match, and that the card and zones are structurally consistent. It validates the resulting game state before marking the event as replaced. A failed move leaves both the original game state and replacement window unchanged.

It does not discover replacement effects, decide their applicability, infer the result from card text, or model non-zone outcomes such as creating tokens, changing control, or replacing an event with a different action. Those require dedicated verified resolvers and remain UNKNOWN here.

Official basis: Comprehensive Game Rules Ver.1.55, rules 609.3, 609.4, 609.8 and the existing verified card-movement primitive. A replaced original event is not treated as having occurred (609.4).
