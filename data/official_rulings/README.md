# Official Q&A ruling records

Official Q&A entries are stored individually under `data/official_rulings/`.

Each record must preserve:
- Official source URL and publication/retrieval dates
- Question and answer text
- Referenced cards and comprehensive-rule sections
- A narrow scope statement
- Explicit limitations against overgeneralizing the ruling

A record may be marked `verified` only after its official detail page is opened and its answer is read. A verified source record is not proof that the corresponding interaction is already implemented in the game engine. Engine support requires a separate rule implementation and interaction tests.

## 2026-12-18 メモッタ関連Q&A
The official detail pages 49916-49931 were opened and their answers read individually. Records 49916-49931 are registered as `verified`. The Q&A list also links to 49954 (デュエパーティー), which is a separate format-specific question; it must not be merged into the 49916-49931 sequence. The official detail page 49954 was also opened and its answer read, but this batch does not register it as a general-format ruling because its page is explicitly labeled デュエパーティー. Its answer states that the same 《天災 デドダム》 can be summoned or put into the battle zone again in the same turn under the デュエパーティー same-name restriction: the once-per-turn restriction applies to 《秘王邪伏 メモッタ》, not 《天災 デドダム》.

All verified records remain source evidence only. They do not imply that the game engine implements the interactions. Each interaction requires separate rule logic and tests.