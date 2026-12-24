# Official Dimension Card source records

Checked against Takara Tomy's official card detail pages and official Q&A on 2026-12-24.

## Physical-card identity examples

The official catalog identifies the following four print records as the four cards used in the Dimension Card combination for 《境界主クゥオーン・ゲルド》:

| Component | SPR print ID | SEC print ID | Official detail |
|---|---|---|---|
| 《久遠の本質の光芒》 | `dm26rp4-SPR002` | `dm26rp4-SEC001` | https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SPR002 |
| 《久遠の本質の湧水》 | `dm26rp4-SPR003` | `dm26rp4-SEC002` | https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SPR003 |
| 《久遠の本質の燎火》 | `dm26rp4-SPR004` | `dm26rp4-SEC003` | https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SPR004 |
| 《久遠の本質の霊脈》 | `dm26rp4-SPR005` | `dm26rp4-SEC004` | https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SPR005 |

The SEC and SPR pages are separate official print records. Do not collapse their print IDs, illustration metadata, or source-page identities. The official catalog pages show the same Dimension Card structure and combination instruction; runtime identity should retain the exact print record used by ingestion.

## Verified rule and ruling facts

- Comprehensive Rules Ver.1.55, 823.1 defines a Dimension Card as one physical Twin-Pact card containing a Dimension Spell and a Dimension Cell.
- 823.1a: when treated as the Dimension Spell, only the Spell-side characteristics apply.
- 823.1b: the Cell cannot be executed alone; it has no cost, name, or race; cost references treat it as 0.
- 823.2: the specified Dimension Cards in the specified zone can have their Cell sides combined and executed by paying the specified cost.
- 823.2a: the combined card has only the combined-face characteristics, not the Dimension Spell-side characteristics.
- Official Q&A 49932 additionally explains that the physical Dimension Card itself has both Spell and Cell characteristics as a card in a zone. It gives 《境界主クゥオーン・ゲルド / 久遠の本質の燎火》 as a multicolor card (Darkness + Fire) and explains that the graveyard card counts as a Spell and as Fire for the cited power-modifying examples.
- Official Q&A 49933 says the physical card's name is only the Spell-side name; two copies cannot be treated as two differently named cards.

## Important implementation boundary

These public pages are authoritative source material, but a URL or caller-supplied print ID alone is not proof that a runtime `CardFaceDefinition` was ingested from that page. A future trusted ingestion boundary must retain and validate at least the exact official print ID, source URL, retrieved source snapshot or content digest, face role, and the binding of the Spell/Cell/combined faces to the same physical print record. A caller must not be able to mint a verified record by passing a boolean or by copying the visible type marker.

Until that boundary exists, the current fail-closed `UNKNOWN` behavior remains intentional. This document is a verified source index, not a runtime trust token and not permission to execute a Cell by itself.

## Official sources

- Rules index (Ver.1.55, updated 2026-12-18): https://dm.takaratomy.co.jp/rule/rulechange/
- Ver.1.55 PDF: https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf
- Q&A 49932: https://dm.takaratomy.co.jp/rule/qa/49932/
- Q&A 49933: https://dm.takaratomy.co.jp/rule/qa/49933/
- Official card search: https://dm.takaratomy.co.jp/card/
