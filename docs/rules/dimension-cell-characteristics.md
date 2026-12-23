# Dimension Cell characteristic projection

Official basis: Duel Masters Comprehensive Game Rules Ver.1.55, rule 823.1b (updated 2026-12-18).

Rule 823.1b states that a Dimension Cell cannot be executed by itself and has no cost, name, or race; when its cost is referenced, it is treated as 0. The implementation must not infer characteristics that the rule does not specify.

**Current trust boundary:** `CardFaceDefinition` stores printed fields and validates their structure, but it does not record trusted official-source provenance. A synthetic object that merely includes the `ディメンジョン・セル` type marker is not proof of official card identity. Therefore both standalone-execution evaluation and characteristic projection currently return `UNKNOWN` for all supplied faces. They must not return `ILLEGAL` or project the rule's characteristics until an official ingestion boundary can bind a verified official record and its face identity immutably to the runtime definition.

The projection result type is retained for the future verified path. No source face is mutated. Do not treat catalog membership or caller-supplied booleans as provenance.

Sources:
- https://dm.takaratomy.co.jp/rule/rulechange/316690/
- https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf
