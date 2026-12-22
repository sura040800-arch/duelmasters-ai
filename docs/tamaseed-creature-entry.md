# Tamaseed/Creature entry-time classification

## Official source

- Official Q&A 49939: https://dm.takaratomy.co.jp/rule/qa/49939/

The official answer states that if a Tamaseed/Creature does not meet its condition to be a creature at the moment it enters the battle zone, it is not treated as a creature having entered. Meeting that condition later does not retroactively count as a creature entering.

## Implemented gate

`record_tamaseed_creature_entry` snapshots the verified creature status at the entry event and records whether that event counts as a creature entering. Later characteristic observations leave the original event record unchanged.

## Deliberate boundary

The caller must identify the Tamaseed/Creature and provide its verified characteristics at the exact entry moment. This module does not calculate the condition, process card effects, or maintain turn-wide summon restrictions. It is not a general entry-event classifier for other card types.
