# Official Q&A ruling records

Official Q&A entries are stored individually under `data/official_rulings/`.

A record may be marked `verified` only after its official detail page or full official Q&A result is opened and its answer is read and checked. A verified source record is not proof that the corresponding interaction is implemented in the game engine. Engine support requires separate rule logic and interaction tests.

## 2026-12-18 batch

Records 49912-49931 now have individually verified source records. In particular, records 49924-49930 were previously left `listed_unverified`; on 2026-12-22 their official detail pages were opened directly and each answer was checked against the official page. Their verification status now reflects source review only, not implementation in the game engine.

Do not infer answers from question wording, neighboring Q&A, card text, or numeric IDs. If an official answer cannot be read and checked, preserve UNKNOWN. Engine support remains separate from source verification. On 2026-12-22, official Dimension Card Q&A 49932 and 49933 were also opened individually, their question/answer text checked, and registered as verified source records.


## Official card-text records

Card-specific printed text that has been checked directly against the official card detail page may be stored separately from Q&A records. For example, `card_quaon_gerdo.json` records the official optional replacement text for 《境界主クゥオーン・ゲルド》 and its official alternate printing. This is a card-text source record, not an official Q&A ruling and not proof of engine implementation. Interpretive boundaries, especially multi-card departure under rule 109.2b and replacement ordering under rules 101.5/609, remain separate.

## 2026-12-18 batch (continued)

Records 49934-49936 were individually opened and checked against their official detail pages on 2026-12-22. They cover attack continuation after an in-attack cost change (49934), the shield owner chosen by an opponent's choice effect on 《深淵天使 ゴルド＝ゴルドラン》 (49935), and choosing all cost-reduction effects before applying them plus the original summon-declaration payment threshold (49936). These are source records only; they do not imply engine implementation.

## 2026-12-18 batch (continued)

Records 49937-49943 were individually opened and checked against their official detail pages on 2026-12-22. They cover Tamaseed/Creature card-type handling (49937), attack cancellation when it ceases to be a creature during an attack (49938), creature-entry counting when the creature condition is not met on entry (49939), two-race Mecreid selection (49940), preselection of multiple summoned creatures and evolution-source availability (49941), an untapped creature's leave-triggered ability (49942), and Stay Burst activation requirements (49943). These are source records only; they do not imply engine implementation.
