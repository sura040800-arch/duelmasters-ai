"""Evidence-gated battle loser transition.

The legacy caller-acknowledgement API is intentionally non-authorizing. A
production BATTLE_COMMIT transition must be implemented against the shared
EvidenceIssuer contract before any battle loser can move.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .battle_flow import BattleFlow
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
    """Reject legacy caller claims until a shared BATTLE_COMMIT receipt exists.

    None of the supplied flow results, booleans, destination maps, or
    prevention maps are authoritative evidence. This compatibility entry point
    therefore cannot return LEGAL or mutate GameState. The replacement
    production API must consume a one-use shared receipt against an expected
    binding reconstructed from live state.
    """
    del (
        flow,
        attacker_zone_id,
        defender_zone_id,
        loser_destination_by_card,
        destruction_or_leave_prevention_by_card,
        destruction_and_replacements_checked,
        destination_authorization_checked,
    )
    return BattleCommitResult(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "共有EvidenceIssuerの正式なBATTLE_COMMIT証拠がないため、敗者移動を認可できません",
            SOURCE,
        ),
        game_state,
    )
