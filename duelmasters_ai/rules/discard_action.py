"""Verified one-card discard action (Comprehensive Rules Ver.1.55, 701.7a-b).

The affected player chooses from their own hand. This action commits only when
replacement effects have been checked and none applies; replacement handling
must use its dedicated resolver. A card moved elsewhere by replacement is not
treated as discarded.
"""
from dataclasses import dataclass

from duelmasters_ai.game.state import ZoneKind
from .card_resolution import move_resolved_card
from .replacement_effects import ReplacementEventStatus, ReplacementWindow
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55: 606.2 / 701.7a-b"


@dataclass(frozen=True)
class DiscardResult:
    decision: RuleDecision
    game_state: object
    discarded_card_instance_id: str | None = None
    actually_discarded: bool = False


@dataclass(frozen=True)
class ReplacementAwareDiscardResult:
    """Discard result plus the replacement window's final recorded state."""
    decision: RuleDecision
    discard_result: DiscardResult | None
    replacement_window: ReplacementWindow


def discard_one_from_own_hand(
    game_state,
    *,
    affected_player_id: str,
    choosing_player_id: str,
    hand_zone_id: str,
    graveyard_zone_id: str,
    selected_card_instance_id: str | None,
    effect_instruction_verified: bool,
    zone_identities_verified: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
) -> DiscardResult:
    """Resolve one 'that player chooses and discards a card' instruction.

    If the affected player's hand is empty, the impossible discard is skipped
    (606.2) and the caller may continue with later instructions. If a
    replacement applies or its status is unknown, this function does not move
    the card and returns UNKNOWN.
    """
    def stop(status, reason):
        return DiscardResult(RuleDecision(status, reason, SOURCE), game_state)

    flags = (
        effect_instruction_verified, zone_identities_verified,
        replacement_effects_checked, no_replacement_applies,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "効果・ゾーン・置換効果の確認値が不正です")
    if not effect_instruction_verified or not zone_identities_verified:
        return stop(DecisionStatus.UNKNOWN, "効果指示またはゾーンの確認が完了していません")
    if not replacement_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "捨てるカードに関する置換効果の確認が完了していません")
    if not no_replacement_applies:
        return stop(DecisionStatus.UNKNOWN, "置換効果が適用される、または適用有無が未確定です")
    if any(not isinstance(value, str) or not value.strip() for value in (
        affected_player_id, choosing_player_id, hand_zone_id, graveyard_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤーまたはゾーンを特定できません")
    if choosing_player_id != affected_player_id:
        return stop(DecisionStatus.ILLEGAL, "捨てるカードは影響を受けるプレイヤー自身が選びます")
    if hand_zone_id == graveyard_zone_id:
        return stop(DecisionStatus.UNKNOWN, "手札と墓地のゾーン識別が同一です")

    from duelmasters_ai.game.state import GameState
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    zones = {zone.zone_id: zone for zone in game_state.zones}
    hand = zones.get(hand_zone_id)
    graveyard = zones.get(graveyard_zone_id)
    if hand is None or graveyard is None:
        return stop(DecisionStatus.UNKNOWN, "手札または墓地ゾーンが存在しません")
    if hand.kind is not ZoneKind.HAND or graveyard.kind is not ZoneKind.GRAVEYARD:
        return stop(DecisionStatus.UNKNOWN, "手札から墓地への移動であることを公式ゾーン種別で確認できません")
    if hand.owner_id != affected_player_id or graveyard.owner_id != affected_player_id:
        return stop(DecisionStatus.ILLEGAL, "手札・墓地が影響を受けるプレイヤーのものではありません")

    if not hand.cards:
        if selected_card_instance_id is not None:
            return stop(DecisionStatus.UNKNOWN, "手札が空なのに捨てるカードが指定されています")
        return DiscardResult(
            RuleDecision(DecisionStatus.LEGAL, "手札が空のため捨てる処理を行わず、後続の指示へ進めます", SOURCE),
            game_state,
        )
    if not isinstance(selected_card_instance_id, str) or not selected_card_instance_id.strip():
        return stop(DecisionStatus.UNKNOWN, "手札から選ばれたカードを特定できません")
    selected = next((card for card in hand.cards if card.instance_id == selected_card_instance_id), None)
    if selected is None:
        return stop(DecisionStatus.ILLEGAL, "選択カードが影響を受けるプレイヤーの手札にありません")
    if selected.owner_id != affected_player_id:
        return stop(DecisionStatus.ILLEGAL, "選択カードの所有者が一致しません")

    moved = move_resolved_card(
        game_state,
        player_id=affected_player_id,
        card_instance_id=selected_card_instance_id,
        source_zone_id=hand_zone_id,
        destination_zone_id=graveyard_zone_id,
        resolution_complete=True,
        destination_rule_checked=True,
        movement_authorization_checked=True,
        movement_authorized=True,
        destination_tapped=False,
    )
    if moved.decision.status is not DecisionStatus.LEGAL:
        return stop(moved.decision.status, moved.decision.reason)
    return DiscardResult(
        RuleDecision(DecisionStatus.LEGAL, "影響を受けるプレイヤーが選んだ手札1枚を墓地に置きました", SOURCE),
        moved.game_state,
        selected_card_instance_id,
        True,
    )


def discard_one_from_hand_with_replacement_window(
    game_state,
    *,
    replacement_window: ReplacementWindow,
    affected_player_id: str,
    choosing_player_id: str,
    hand_zone_id: str,
    graveyard_zone_id: str,
    selected_card_instance_id: str,
    effect_instruction_verified: bool,
    zone_identities_verified: bool,
) -> ReplacementAwareDiscardResult:
    """Use the shared replacement window before committing a discard.

    This adapter commits only when the window is open, belongs to the exact
    selected physical card, and has no eligible replacement candidates. If any
    candidate is eligible, it returns UNKNOWN and leaves both state objects
    unchanged so the dedicated replacement-choice flow can resolve it.
    It deliberately does not infer what an applied replacement means for
    whether a card was discarded.
    """
    def stop(reason: str) -> ReplacementAwareDiscardResult:
        decision = RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        return ReplacementAwareDiscardResult(decision, None, replacement_window)

    if not isinstance(replacement_window, ReplacementWindow):
        return stop("共通の置換ウィンドウを確認できません")
    if replacement_window.event.status is not ReplacementEventStatus.OPEN:
        return stop("置換ウィンドウが未解決状態ではありません")
    if replacement_window.event.subject_instance_id != selected_card_instance_id:
        return stop("置換イベントの対象カードと捨てるカードが一致しません")
    eligible_decision, eligible_ids = replacement_window.eligible_choices()
    if eligible_decision.status is not DecisionStatus.LEGAL:
        return ReplacementAwareDiscardResult(eligible_decision, None, replacement_window)
    if eligible_ids:
        return stop("適用可能な置換効果があります。共通の置換選択処理で解決してから再開してください")

    discard = discard_one_from_own_hand(
        game_state,
        affected_player_id=affected_player_id,
        choosing_player_id=choosing_player_id,
        hand_zone_id=hand_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        selected_card_instance_id=selected_card_instance_id,
        effect_instruction_verified=effect_instruction_verified,
        zone_identities_verified=zone_identities_verified,
        replacement_effects_checked=True,
        no_replacement_applies=True,
    )
    if discard.decision.status is not DecisionStatus.LEGAL:
        return ReplacementAwareDiscardResult(discard.decision, discard, replacement_window)
    completed_decision, completed_window = replacement_window.complete_unreplaced_event()
    if completed_decision.status is not DecisionStatus.LEGAL:
        return ReplacementAwareDiscardResult(completed_decision, None, replacement_window)
    return ReplacementAwareDiscardResult(discard.decision, discard, completed_window)
