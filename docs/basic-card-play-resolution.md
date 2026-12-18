# Basic creature and spell play resolution

Implemented from the official Duel Masters Comprehensive Game Rules Ver.1.54:

- Rule 301.2: a creature enters the battle zone when summoned.
- Rule 302.2: after a spell is cast, its instructions are processed in written order, then it is put into the graveyard.

`resolve_basic_card_play` is a narrow routing layer for these two ordinary cases. It requires the card type, completion of the summon or spell text, replacement-effect review, and movement authority to be explicitly verified. Missing rule verification returns `UNKNOWN`; incomplete processing or unauthorized movement is rejected.

This does not parse card text, execute spell effects, discover triggers, apply replacement effects, or implement Twin-Pact and other special card types. Such cases remain unsupported and must not be guessed. The destination zone identifiers are supplied by the caller's verified game-state mapping.
