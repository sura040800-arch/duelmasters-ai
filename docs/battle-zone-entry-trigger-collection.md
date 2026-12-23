# Battle-zone entry trigger collection

## Scope

This module adds a fail-closed collection boundary for abilities triggered when
one or more cards enter the battle zone. It adds only caller-verified matches
to the existing `TriggerQueue`; it does not parse card text, infer trigger
conditions, declare triggers, resolve effects, or run state-based actions.

## Official basis

- Duel Masters Comprehensive Rules Ver.1.55, rule 603.3: triggered abilities
  become pending and are processed in turn-player order.
- Rule 603.5a: whenever one or more cards enter the battle zone, check all
  battle-zone-entry triggers, including abilities on cards that just entered.
- Rule 603.5b: continuous effects that add or change characteristics apply
  immediately as a card enters; characteristic-based trigger checks use those
  resulting characteristics.
- Official PDF: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf

## Safety boundary

The caller must provide a complete scan of eligible abilities, including
abilities on existing battle-zone cards and newly entered cards. Each candidate
must already have an official-source-verified triggered ability definition,
its source's post-event battle-zone presence, whether the ability is active
after immediate continuous effects, and whether its trigger condition matched.
If the scan or any rule fact is incomplete, collection returns UNKNOWN and
leaves the queue unchanged.

The function does not handle choice declarations required by some triggered
abilities (603.3a), ordering decisions, or effect resolution. Those remain
separate steps. It does not claim to discover arbitrary triggers from raw
printed text.
