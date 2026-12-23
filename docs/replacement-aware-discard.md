# Replacement-aware discard action

Official basis: Duel Masters Comprehensive Game Rules Ver.1.55, rules 606.2 and 701.7a-b. The shared replacement window is governed by Ver.1.55 rules 609.3, 609.8, and 609.9.

`discard_one_from_hand_with_replacement_window` connects a one-card discard to the existing shared replacement-choice model.

- It requires an open replacement event for the exact selected physical card.
- If no eligible replacement candidate exists, it records the event as completed without replacement and delegates the actual hand-to-graveyard movement to the verified discard action.
- If one or more replacement candidates are eligible, it returns UNKNOWN without moving the card. The caller must resolve the shared replacement window first.
- It does not infer the result of an applied replacement or whether that result still counts as a discard.
- The existing lower-level discard action remains available for callers that have independently verified no replacement applies.

This is a narrow integration step, not general replacement-effect discovery or automatic resolution.


## Wild Galawald: continuing after a replaced discard

`resume_wild_galawald_after_replaced_discard` resumes only after the shared replacement resolver has:
1. marked the exact selected-card event as `REPLACED`,
2. recorded the applied replacement and its resulting-event description, and
3. applied the replacement outcome to the game state, which is then structurally checked and required to contain the physical card exactly once.

The original discard is recorded as not having occurred (Comprehensive Rules 609.4). The function does not count the card as discarded or claim a discard-trigger event. It nevertheless advances Wild Galawald to its following optional-draw instruction because the official ruling change 31661 says that when the later instruction does not explicitly refer to the result of the earlier action, it can still be resolved after that action is replaced. The ruling's examples include a discard followed by a draw count that does not refer to the discarded cards.

Official references:
- [Official ruling change 31661](https://dm.takaratomy.co.jp/rule/rulechange/31661/) (especially the “変更にならない例２” section).
- [Official Q&A 39663](https://dm.takaratomy.co.jp/rule/qa/39663/) (a discard replaced by a hand-retention effect still permits the following instruction in that card's text).
- [Comprehensive Rules Ver.1.55, rule 609.4](https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf).

This resumes the effect sequence; it does not itself apply the replacement effect or mutate the card's zone.
