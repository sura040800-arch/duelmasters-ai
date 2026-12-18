# Verified post-resolution card movement

This module provides a generic immutable zone transfer after a card's resolution has completed.

The engine deliberately does not infer the destination from a card's type, text, or effect. The caller must first verify the applicable official rule, card text, and replacement effects, then provide `destination_rule_checked=True` and the destination zone. Missing verification returns UNKNOWN; incomplete resolution is rejected.

The transfer checks the source zone, card instance, ownership, destination, duplicate instances, and resulting state structure. The original game state is not mutated.

This is not a spell/creature resolver and does not implement the complete post-resolution rules. It is only a safe state transition primitive for a destination already determined by a verified rules process.

Movement authority and the tapped/untapped state in the destination zone must also be explicitly verified by the caller. The module does not equate card ownership with control: an effect may move another player's card. An unchecked authority returns UNKNOWN; a verified lack of authority returns ILLEGAL.
