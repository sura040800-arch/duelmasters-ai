# Q&A 49942: untapped source and leave-zone triggers

Official ruling: https://dm.takaratomy.co.jp/rule/qa/49942/

The official answer confirms that 《深淵鎧竜 ワイルド＝ガラワルド》 resolves its triggered ability when another element is destroyed during its controller's turn, even while the source creature is untapped.

`evaluate_other_element_left_battle_zone_trigger` implements only the verified event gate: the source is in the battle zone, the controller is the turn player, and a different element leaves the battle zone. The source's tapped state is intentionally not part of the input, so it cannot incorrectly suppress the trigger.

The function adds a `PendingTrigger` to the existing queue. It does not resolve the opponent's discard or the controller's draw; those remain separate effect resolution steps. Incomplete or unverified event detection returns UNKNOWN and does not queue anything. This module is not a general card-text parser.
