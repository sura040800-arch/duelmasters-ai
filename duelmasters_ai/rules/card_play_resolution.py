"""Fail-closed post-play movement until a shared trusted receipt exists.

Official basis: Comprehensive Game Rules Ver.1.55, 301.2, 302.2 and
601.1f-601.1g. Caller booleans and card-kind strings are not authorization.
"""
from dataclasses import dataclass
from typing import Literal

from .card_resolution import CardMoveResult
from .status import DecisionStatus, RuleDecision

CardPlayKind = Literal["creature", "spell"]
SOURCE = "総合ゲームルール Ver.1.55: 301.2 / 302.2 / 601.1f-601.1g"


@dataclass(frozen=True)
class CardPlayResolution:
    decision: RuleDecision
    result: CardMoveResult | None = None


def resolve_basic_card_play(
    game_state,
    *,
    card_kind: str,
    card_kind_checked: bool,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    battle_zone_id: str,
    graveyard_zone_id: str,
    summon_completed: bool,
    spell_text_processed_in_order: bool,
    replacement_effects_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    creature_enters_tapped: bool,
) -> CardPlayResolution:
    """Do not move a card without the integration-owned one-use receipt.

    The legacy arguments remain temporarily for call-site compatibility only.
    None of them, alone or in combination, proves card identity/type,
    resolution, replacement handling, or movement authority.
    """
    return CardPlayResolution(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "共有発行器の現行GameState・物理カード・実行イベント・移動先に束縛された一回限りの証拠が未接続です",
            SOURCE,
        )
    )
