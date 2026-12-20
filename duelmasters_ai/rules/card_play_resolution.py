"""Rule-grounded basic play resolution for creatures and spells.

Official basis: Comprehensive Game Rules Ver.1.55, 301.2 and 302.2.
This adapter handles only the ordinary post-play destination. It does not
interpret card text, replacement effects, triggers, or special card types.
"""
from dataclasses import dataclass
from typing import Literal

from .card_resolution import CardMoveResult, move_resolved_card
from .status import DecisionStatus, RuleDecision

CardPlayKind = Literal["creature", "spell"]
SOURCE = "総合ゲームルール Ver.1.55: 301.2 / 302.2"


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
    """Apply only the ordinary creature/spell destination after verified play."""
    def stop(status, reason):
        return CardPlayResolution(RuleDecision(status, reason, SOURCE))

    if not card_kind_checked:
        return stop(DecisionStatus.UNKNOWN, "カードタイプが公式情報で確認されていません")
    if card_kind not in ("creature", "spell"):
        return stop(DecisionStatus.UNKNOWN, "このカードタイプの実行後処理は未対応です")
    if not replacement_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "移動先に関わる置換効果を確認できていません")
    if not movement_authorization_checked:
        return stop(DecisionStatus.UNKNOWN, "カード移動の権限を確認できていません")
    if not movement_authorized:
        return stop(DecisionStatus.ILLEGAL, "カード移動の権限がありません")

    if card_kind == "creature":
        if not summon_completed:
            return stop(DecisionStatus.ILLEGAL, "召喚処理が完了していません")
        destination = battle_zone_id
        tapped = creature_enters_tapped
        detail = "総合ゲームルール301.2に基づくクリーチャーの移動"
    else:
        if not spell_text_processed_in_order:
            return stop(DecisionStatus.ILLEGAL, "呪文の文章を記載順に処理し終えていません")
        destination = graveyard_zone_id
        tapped = False
        detail = "総合ゲームルール302.2に基づく呪文の処理後の移動"

    moved = move_resolved_card(
        game_state,
        player_id=player_id,
        card_instance_id=card_instance_id,
        source_zone_id=source_zone_id,
        destination_zone_id=destination,
        resolution_complete=True,
        destination_rule_checked=True,
        movement_authorization_checked=True,
        movement_authorized=True,
        destination_tapped=tapped,
    )
    if moved.decision.status is not DecisionStatus.LEGAL:
        return CardPlayResolution(moved.decision, moved)
    return CardPlayResolution(
        RuleDecision(DecisionStatus.LEGAL, detail, SOURCE),
        moved,
    )
