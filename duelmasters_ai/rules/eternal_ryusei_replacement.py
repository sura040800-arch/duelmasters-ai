"""Official, card-specific applicability check for Eternal Ryusei Kaiser's discard replacement.

This is deliberately not a general card-text parser. It recognizes only
officially identified printings and requires the caller to verify that the
current event is a discard caused by an opponent's spell or creature ability.
"""
from duelmasters_ai.game.state import GameState
from .replacement_effects import ReplacementEventStatus, ReplacementWindow
from .status import DecisionStatus, RuleDecision

CARD_NAME = "永遠のリュウセイ・カイザー"
OFFICIAL_CARD_REFERENCE = "https://dm.takaratomy.co.jp/card/detail/?id=dmr02-s03"
OFFICIAL_RULE_REFERENCE = "総合ゲームルール Ver.1.55: 609.3 / 609.8 / 609.9"
SUPPORTED_PRINTING_IDS = frozenset({
    "dmr02-s03", "dmd13-009", "dmd20-016", "dmx22b-094",
    "dmbd05-003", "dmbd09-006", "dmex15-a029", "dm23bd4-015",
    "dm26sd1-j002f", "dmex17-cho19",
})


def register_eternal_ryusei_discard_replacement(
    game_state: GameState,
    *,
    replacement_window: ReplacementWindow,
    card_instance_id: str,
    card_definition_id: str,
    hand_zone_id: str,
    effect_controller_id: str,
    effect_source_kind: str,
    discard_event_verified: bool,
) -> tuple[RuleDecision, ReplacementWindow]:
    """Register Ryusei's own replacement only for its verified printed condition.

    The physical Ryusei card must be the exact subject of an open discard event
    and be in its owner's hand. The discard must be caused by an opponent's
    spell or creature ability. This only registers a candidate; it does not
    choose whether to use the optional replacement or move the card.
    """
    def stop(status: DecisionStatus, reason: str):
        return RuleDecision(status, reason, OFFICIAL_RULE_REFERENCE), replacement_window

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if not isinstance(replacement_window, ReplacementWindow):
        return stop(DecisionStatus.UNKNOWN, "共通の置換ウィンドウを確認できません")
    if replacement_window.event.status is not ReplacementEventStatus.OPEN:
        return stop(DecisionStatus.UNKNOWN, "置換イベントが未解決状態ではありません")
    if not isinstance(card_instance_id, str) or not card_instance_id.strip():
        return stop(DecisionStatus.UNKNOWN, "対象の物理カードを特定できません")
    if replacement_window.event.subject_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換イベントの対象とリュウセイが一致しません")
    if not isinstance(card_definition_id, str) or card_definition_id.lower() not in SUPPORTED_PRINTING_IDS:
        return stop(DecisionStatus.UNKNOWN, "公式確認済みの永遠のリュウセイ・カイザーのカードIDではありません")
    if not isinstance(hand_zone_id, str) or not hand_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "手札ゾーンを特定できません")
    if not isinstance(effect_controller_id, str) or not effect_controller_id.strip():
        return stop(DecisionStatus.UNKNOWN, "捨てさせる効果のコントローラーを特定できません")
    if effect_source_kind not in ("spell", "creature_ability"):
        return stop(DecisionStatus.UNKNOWN, "発生源が相手の呪文またはクリーチャーの能力か確認できません")
    if type(discard_event_verified) is not bool or not discard_event_verified:
        return stop(DecisionStatus.UNKNOWN, "現在のイベントが捨てる指示であることを確認できません")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    hand = zones.get(hand_zone_id)
    if hand is None:
        return stop(DecisionStatus.UNKNOWN, "指定された手札ゾーンが存在しません")
    matches = [
        card for zone in game_state.zones for card in zone.cards
        if card.instance_id == card_instance_id
    ]
    if len(matches) != 1:
        return stop(DecisionStatus.UNKNOWN, "対象の物理カードがゲーム状態内に一意に存在しません")
    card = matches[0]
    if card not in hand.cards:
        return stop(DecisionStatus.ILLEGAL, "永遠のリュウセイ・カイザーが所有者の手札にありません")
    if hand.owner_id != card.owner_id:
        return stop(DecisionStatus.UNKNOWN, "手札ゾーンとカード所有者が一致しません")
    if effect_controller_id == card.owner_id:
        return stop(DecisionStatus.ILLEGAL, "自分の効果による捨てる指示にはこの置換効果は適用できません")
    if card.owner_id not in (replacement_window.turn_player_id, replacement_window.non_turn_player_id):
        return stop(DecisionStatus.UNKNOWN, "カード所有者が置換ウィンドウの参加プレイヤーではありません")
    if effect_controller_id not in (replacement_window.turn_player_id, replacement_window.non_turn_player_id):
        return stop(DecisionStatus.UNKNOWN, "効果コントローラーが置換ウィンドウの参加プレイヤーではありません")

    replacement_id = f"eternal-ryusei-discard:{card_instance_id}"
    decision, updated = replacement_window.register_candidate(
        replacement_id, card.owner_id, card_instance_id,
        applicability_verified=True,
        applicability_reference=(
            f"公式カードテキスト《{CARD_NAME}》: {OFFICIAL_CARD_REFERENCE}; "
            "相手の呪文またはクリーチャーの能力による手札からの捨てる処理"
        ),
    )
    if decision.status is not DecisionStatus.LEGAL:
        return decision, replacement_window
    return (
        RuleDecision(
            DecisionStatus.LEGAL,
            "公式カードテキストと盤面条件が一致した置換候補を登録しました。使用するかは所有者の選択待ちです",
            OFFICIAL_RULE_REFERENCE,
        ),
        updated,
    )

from .replacement_application import ReplacementApplicationResult, apply_verified_zone_replacement

SUPPORTED_PRINTING_IDS = SUPPORTED_PRINTING_IDS | frozenset({"dmex17-cho19"})


def apply_eternal_ryusei_discard_replacement(
    game_state: GameState,
    *,
    replacement_window: ReplacementWindow,
    player_id: str,
    card_instance_id: str,
    card_definition_id: str,
    hand_zone_id: str,
    battle_zone_id: str,
    replacement_chosen: bool,
    hand_zone_identity_verified: bool,
    battle_zone_identity_verified: bool,
) -> ReplacementApplicationResult:
    """Commit the owner's chosen replacement: hand -> battle zone, untapped.

    This function is only for the branch where the owner chose to use the
    optional replacement. The caller must verify the hand/battle-zone
    identities and the player's choice. The shared replacement window still
    enforces the current replacement-choice order.
    """
    def stop(status: DecisionStatus, reason: str):
        return ReplacementApplicationResult(
            RuleDecision(status, reason, OFFICIAL_RULE_REFERENCE),
            game_state,
            replacement_window,
        )

    if not isinstance(replacement_window, ReplacementWindow):
        return stop(DecisionStatus.UNKNOWN, "共通の置換ウィンドウを確認できません")
    if not isinstance(card_definition_id, str) or card_definition_id.lower() not in SUPPORTED_PRINTING_IDS:
        return stop(DecisionStatus.UNKNOWN, "公式確認済みのカード印刷版ではありません")
    if type(replacement_chosen) is not bool or not replacement_chosen:
        return stop(DecisionStatus.ILLEGAL, "所有者が置換効果を選択していません")
    if type(hand_zone_identity_verified) is not bool or not hand_zone_identity_verified:
        return stop(DecisionStatus.UNKNOWN, "移動元が所有者の手札であることを確認できません")
    if type(battle_zone_identity_verified) is not bool or not battle_zone_identity_verified:
        return stop(DecisionStatus.UNKNOWN, "移動先がバトルゾーンであることを確認できません")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, card_instance_id, hand_zone_id, battle_zone_id
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・カード・ゾーンを特定できません")
    if replacement_window.event.subject_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換イベントの対象と永遠のリュウセイが一致しません")
    expected_id = f"eternal-ryusei-discard:{card_instance_id}"
    candidate = next(
        (item for item in replacement_window.candidates if item.replacement_id == expected_id),
        None,
    )
    if candidate is None:
        return stop(DecisionStatus.UNKNOWN, "この物理カードに対応する公式確認済み置換候補がありません")
    if candidate.controller_id != player_id or candidate.source_card_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換候補の所有者または発生源カードが一致しません")

    return apply_verified_zone_replacement(
        game_state,
        replacement_window=replacement_window,
        replacement_id=expected_id,
        player_id=player_id,
        card_instance_id=card_instance_id,
        source_zone_id=hand_zone_id,
        outcome_kind="move",
        resulting_event_description=(
            "永遠のリュウセイ・カイザーの任意置換により、手札から墓地への移動を "
            "所有者のバトルゾーンへの移動に置き換えた"
        ),
        replacement_outcome_verified=True,
        destination_zone_id=battle_zone_id,
        destination_tapped=False,
    )
