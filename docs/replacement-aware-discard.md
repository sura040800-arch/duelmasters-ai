# Replacement-aware discard action

Official basis: Duel Masters Comprehensive Game Rules Ver.1.55, rules 606.2 and 701.7a-b. The shared replacement window is governed by Ver.1.55 rules 609.3, 609.8, and 609.9.

`discard_one_from_hand_with_replacement_window` connects a one-card discard to the existing shared replacement-choice model.

- It requires an open replacement event for the exact selected physical card.
- If no eligible replacement candidate exists, it records the event as completed without replacement and delegates the actual hand-to-graveyard movement to the verified discard action.
- If one or more replacement candidates are eligible, it returns UNKNOWN without moving the card. The caller must resolve the shared replacement window first.
- It does not infer the result of an applied replacement or whether that result still counts as a discard.
- The existing lower-level discard action remains available for callers that have independently verified no replacement applies.

This is a narrow integration step, not general replacement-effect discovery or automatic resolution.
