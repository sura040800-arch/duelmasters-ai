# Dimension Cell characteristic projection

Official basis: Duel Masters Comprehensive Game Rules Ver.1.55, rule 823.1b, added 2026-12-18.

Official text specifies that a Dimension Cell:
- cannot be executed by itself;
- has no cost, name, or race (tribe);
- is treated as cost 0 when an effect refers to its cost.

The `project_dimension_cell_characteristics` helper exposes only those three explicit characteristic results: `name=None`, `cost=0`, and `tribes=()`. It does not infer civilization, card type, power, or any other characteristic. It is a read-only projection and does not authorize execution or mutate the source face.

The official rule text does not provide a general card-face parser. A face must already be identified and validated as a Dimension Cell; otherwise the result remains UNKNOWN.

Source:
- https://dm.takaratomy.co.jp/rule/rulechange/316690/
- https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf
