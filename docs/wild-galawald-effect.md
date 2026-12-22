# Wild Galawald leave-zone ability sequence

This module sequences the verified ability text for 《深淵鎧竜 ワイルド＝ガラワルド》:

1. Untap the source creature.
2. The opponent chooses one card from their own hand and discards it.
3. Then the controller may draw one card.

## Official basis

- Card text: https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-S009
- Official Q&A 49942: https://dm.takaratomy.co.jp/rule/qa/49942/
  - Confirms the ability resolves even if Wild Galawald is already untapped.
- Comprehensive Rules Ver.1.55:
  - 606.2: perform possible parts when an instruction is impossible; an empty opponent hand skips the discard instruction.
  - 701.7a-b: discard is chosen by the affected player unless specified otherwise.
  - 114.1-114.6a: draw replacement, draw triggers, hand movement, and empty-deck behavior.

## Scope and fail-closed boundaries

- The trigger must already be declared and match the source/controller.
- Trigger discovery and ordering are not performed here.
- Controller verification for the source is supplied by the caller.
- The opponent's discard delegates to the verified discard action. Replacement effects that apply or have not been fully checked remain UNKNOWN; this sequence does not guess their result.
- The optional draw delegates to the existing DrawProcess and DrawCommit pipeline. This module does not discover draw replacements/triggers or move the deck card itself.
- This is a card-specific sequence, not a general card-text interpreter or a complete Duel Masters rules engine.
