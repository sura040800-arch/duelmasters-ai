# Two-race W-Mekreid preselection

## Official sources

- Official Q&A 49940: https://dm.takaratomy.co.jp/rule/qa/49940/
- Official Q&A 49941: https://dm.takaratomy.co.jp/rule/qa/49941/
- Comprehensive Game Rules Ver.1.55: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf

## Implemented behavior

- A candidate creature may match either of the two named races. It does not need both races; two selected cards may both share the same one of the races (Q&A 49940).
- The complete selection of up to two creatures is validated before any of them is summoned.
- Every selected creature must already be summonable at the preselection moment.
- For an evolution creature, an eligible evolution source must already be on the battle zone when the full selection is made. A creature selected alongside it cannot be summoned first to create an evolution source retroactively (Q&A 49941).
- After selection is frozen, the selected cards are confirmed as summoned one at a time and in selection order.

## Deliberate boundary

This is a narrow W-Mekreid sequencing gate for the two-race case in Q&A 49940–49941. The caller must supply verified races, costs, creature/evolution classification, summon restrictions, and evolution-source availability at selection time. This module does not parse card text, inspect the deck, calculate dynamic costs, discover evolution sources, or perform the actual summon/effect-resolution process. Unknown facts stop the action; registering the Q&As does not imply that the full game engine is complete.
