# Verified hand-discard action

This module implements only the one-card discard instruction used by the
official text of 《深淵鎧竜 ワイルド＝ガラワルド》.

Official references:
- Comprehensive Rules Ver.1.55, 606.2: impossible parts are skipped.
- Comprehensive Rules Ver.1.55, 701.7a-b: discard moves a card from hand to
  that player's graveyard; normally the affected player chooses unless the
  effect says otherwise.
- Official card text:
  https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-S009
- Official Q&A 49942:
  https://dm.takaratomy.co.jp/rule/qa/49942/

Safety boundaries:
- The affected player must be the chooser for this effect.
- The selected physical card must be in that player's hand and owned by them.
- The discard is committed only after replacement effects are confirmed checked
  and none applies. Any applicable or unknown replacement stops with UNKNOWN;
  this module does not resolve replacement effects.
- An empty hand skips the impossible discard instruction without changing state.
- This is not the complete Wild Galawald ability: untap, trigger declaration,
  optional draw, draw replacement effects, and end-to-end orchestration remain
  separate work.
