"""Fail-closed battle-loser commit boundary.

Ver.1.55 115.3 and 701.13: a phase adapter and caller acknowledgements do
not establish an authoritative battle result or destruction/replacement result.
Until the integration-owned BATTLE_COMMIT evaluator issues a state-bound,
one-use receipt, this adapter must leave GameState unchanged.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .battle_flow import BattleFlow, BattlePhase
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55 115.3; 701.13a-e"


@dataclass(frozen=True)
class BattleCommitResult:
    decision: RuleDecision
    game_state: "GameState"


def commit_battle_losers(
    game_state: "GameState",
    flow: BattleFlow,
    *,
    attacker_zone_id: str,
    defender_zone_id: str,
    loser_destination_by_card: dict[str, str],
    destruction_or_leave_prevention_by_card: dict[str, bool],
    destruction_and_replacements_checked: bool,
    destination_authorization_checked: bool,
) -> BattleCommitResult:
    """Reject live loser movement until a trusted BATTLE_COMMIT receipt exists.

    The legacy arguments remain temporarily for API compatibility only. Their
    values, including literal True, are not evidence and cannot authorize a
    GameState transition. No card or attachment is moved by this adapter.
    """
    del attacker_zone_id, defender_zone_id
    del loser_destination_by_card, destruction_or_leave_prevention_by_card
    del destruction_and_replacements_checked, destination_authorization_checked

    if flow.phase is not BattlePhase.LOSER_DESTRUCTION:
        reason = "敗者の破壊処理段階ではありません"
    else:
        reason = (
            "統合担当の正式なBATTLE_COMMIT証拠が未接続です。"
            "呼び出し側の確認値だけでは敗者を移動できません"
        )
    return BattleCommitResult(
        RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE),
        game_state,
    )
