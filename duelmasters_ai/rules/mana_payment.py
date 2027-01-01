"""Baseline validation and immutable state update for mana cost payment.

Official Comprehensive Game Rules Ver.1.55: 105.3-105.4a, 107.2,
112.2a-112.2c. Only one-mana-per-card sources are supported here.
Cost modifiers, replacement effects, special mana production, and card-specific
payment instructions must be resolved before calling this function.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class ManaSourceFacts:
    card_instance_id: str
    civilizations: tuple[str, ...]
    tapped: bool
    mana_value: int = 1


@dataclass(frozen=True)
class ManaPaymentResult:
    decision: RuleDecision
    game_state: GameState
    paid_card_ids: tuple[str, ...] = ()


def pay_mana_cost(
    game_state: GameState,
    *,
    player_id: str,
    mana_zone_id: str,
    required_civilizations: tuple[str, ...],
    effective_cost: int,
    sources: tuple[ManaSourceFacts, ...],
    selected_card_ids: tuple[str, ...],
    assigned_civilizations: tuple[tuple[str, str], ...],
    payment_effects_checked: bool,
) -> ManaPaymentResult:
    """Validate and tap exactly the selected mana sources.

    Each selected card can provide only one of its civilizations. Every
    required civilization must be assigned to a distinct card first. Further
    cards are tapped only until the numeric cost is met. If color requirements
    exceed the reduced numeric cost, all required colors are still paid and
    the excess mana is lost, per 112.2b.
    """
    from duelmasters_ai.game.state import GameState, ZoneKind

    source = "総合ゲームルール Ver.1.55 105.3-105.4a, 107.2, 112.2a-112.2c"

    def stop(status, reason):
        return ManaPaymentResult(RuleDecision(status, reason, source), game_state)

    if not payment_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "コスト増減・文明変更・マナ発生に関係する効果が未確認です")
    if not player_id.strip() or effective_cost < 0:
        return stop(DecisionStatus.UNKNOWN, "プレイヤーまたは実際のコストが不正です")
    if len(required_civilizations) != len(set(required_civilizations)):
        return stop(DecisionStatus.UNKNOWN, "必要文明の一覧が重複しています")
    valid_civs = {"光", "水", "闇", "火", "自然"}
    if any(c not in valid_civs for c in required_civilizations):
        return stop(DecisionStatus.UNKNOWN, "未対応または不正な文明情報があります")
    if len(selected_card_ids) != len(set(selected_card_ids)):
        return stop(DecisionStatus.UNKNOWN, "タップ選択カードが重複しています")
    if len({s.card_instance_id for s in sources}) != len(sources):
        return stop(DecisionStatus.UNKNOWN, "マナ供給源のカードIDが重複しています")
    if any(s.mana_value != 1 for s in sources):
        return stop(DecisionStatus.UNKNOWN, "マナシンボルが1以外のカードの支払いは未対応です")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    zones = {z.zone_id: z for z in game_state.zones}
    mana = zones.get(mana_zone_id)
    if mana is None:
        return stop(DecisionStatus.UNKNOWN, "マナゾーンを特定できません")
    if mana.kind is not ZoneKind.MANA:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンが公式のマナゾーンであると確認できません")
    if mana.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "自分のマナゾーンではありません")

    cards = {c.instance_id: c for c in mana.cards}
    facts = {s.card_instance_id: s for s in sources}
    if set(cards) != set(facts):
        return stop(DecisionStatus.UNKNOWN, "マナゾーンのカード情報と文明・マナ情報が一致しません")
    if any(cards[cid].tapped != facts[cid].tapped for cid in cards):
        return stop(DecisionStatus.UNKNOWN, "マナカードのタップ状態情報が一致しません")
    if any(not facts[cid].civilizations and facts[cid].civilizations != ()
           for cid in facts):
        return stop(DecisionStatus.UNKNOWN, "文明情報を確認できません")

    selected = set(selected_card_ids)
    if not selected <= set(cards):
        return stop(DecisionStatus.ILLEGAL, "マナゾーンにないカードが選択されています")
    if any(facts[cid].tapped for cid in selected):
        return stop(DecisionStatus.ILLEGAL, "タップ済みのマナカードは支払いに使えません")
    if any(not facts[cid].civilizations for cid in selected):
        return stop(DecisionStatus.UNKNOWN, "選択カードの文明が不明です")

    assignments = dict(assigned_civilizations)
    if len(assignments) != len(assigned_civilizations):
        return stop(DecisionStatus.UNKNOWN, "文明の割り当てが重複しています")
    if set(assignments) != selected:
        return stop(DecisionStatus.UNKNOWN, "選択した全カードに、使用する文明を1つずつ割り当ててください")
    for cid, civ in assignments.items():
        if civ not in facts[cid].civilizations:
            return stop(DecisionStatus.ILLEGAL, "カードが持たない文明を支払いに使用しています")

    assigned_values = list(assignments.values())
    for civ in required_civilizations:
        if assigned_values.count(civ) != 1:
            return stop(DecisionStatus.ILLEGAL, f"必要な{civ}文明の支払いが不足または重複しています")
    if any(assigned_values.count(civ) > 1 for civ in required_civilizations):
        return stop(DecisionStatus.ILLEGAL, "同じ必要文明を複数枚で重複して支払っています")

    # A multicolor source is assigned exactly one civilization; it cannot
    # satisfy multiple symbols on the same cost.
    required_count = len(required_civilizations)
    if len(selected) < required_count:
        return stop(DecisionStatus.ILLEGAL, "文明支払いに必要な別々のマナカードが足りません")
    if len(selected) < effective_cost:
        return stop(DecisionStatus.ILLEGAL, "マナコストの数値分の支払いが不足しています")
    expected_count = max(required_count, effective_cost)
    if len(selected) != expected_count:
        return stop(DecisionStatus.ILLEGAL, "必要な文明と数値コストを満たす最小枚数を超えてタップしています")

    # Preserve every observed card field and every unrelated GameState relation.
    new_mana_cards = tuple(
        replace(card, tapped=(card.instance_id in selected))
        for card in mana.cards
    )
    new_mana = replace(mana, cards=new_mana_cards)
    new_zones = tuple(new_mana if z.zone_id == mana_zone_id else z
                      for z in game_state.zones)
    updated = replace(
        game_state,
        zones=new_zones,
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "支払い後のゲーム状態が不整合です")
    return ManaPaymentResult(
        RuleDecision(DecisionStatus.LEGAL, "文明を優先し、必要数だけマナカードをタップして支払い完了", source),
        updated, tuple(sorted(selected)),
    )


def _apply_verified_mana_payment_transition(
    game_state: GameState,
    *,
    player_id: str,
    mana_zone_id: str,
    selected_card_ids: tuple[str, ...],
) -> ManaPaymentResult:
    """Apply only the physical tap transition after an audited payment decision.

    This primitive is deliberately not called by pay_mana_cost or any public
    production entry point. The test-local adapter exercises the deterministic
    state transition only; fixture facts are not authorization.

    Ver.1.55 105.3-105.4a and 112.2a-112.2c: tap the exact physical mana
    sources selected by the already-completed trusted payment evaluation.
    """
    from duelmasters_ai.game.state import GameState, ZoneKind

    source = "総合ゲームルール Ver.1.55 105.3-105.4a, 107.2, 112.2a-112.2c"

    def stop(reason: str) -> ManaPaymentResult:
        return ManaPaymentResult(
            RuleDecision(DecisionStatus.UNKNOWN, reason, source), game_state
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("支払い遷移前のGameStateを検証できません")
    if not isinstance(player_id, str) or not player_id.strip():
        return stop("支払いプレイヤーIDが不正です")
    if not isinstance(mana_zone_id, str) or not mana_zone_id.strip():
        return stop("マナゾーンIDが不正です")
    if (
        not isinstance(selected_card_ids, tuple)
        or not selected_card_ids
        or any(not isinstance(card_id, str) or not card_id.strip()
               for card_id in selected_card_ids)
        or len(selected_card_ids) != len(set(selected_card_ids))
    ):
        return stop("支払い物理カードIDが空・不正・重複しています")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    mana = zones.get(mana_zone_id)
    if mana is None or mana.kind is not ZoneKind.MANA:
        return stop("公式マナゾーンを特定できません")
    if mana.owner_id != player_id:
        return stop("マナゾーンの所有者が一致しません")

    cards = {card.instance_id: card for card in mana.cards}
    if not set(selected_card_ids).issubset(cards):
        return stop("支払い対象の物理カードがマナゾーンにありません")
    if any(cards[card_id].owner_id != player_id for card_id in selected_card_ids):
        return stop("支払い対象カードの所有者が一致しません")
    if any(cards[card_id].tapped for card_id in selected_card_ids):
        return stop("タップ済みの物理カードは支払いに使用できません")

    selected = set(selected_card_ids)
    new_mana_cards = tuple(
        replace(card, tapped=True) if card.instance_id in selected else card
        for card in mana.cards
    )
    updated_mana = replace(mana, cards=new_mana_cards)
    updated = replace(
        game_state,
        zones=tuple(
            updated_mana if zone.zone_id == mana_zone_id else zone
            for zone in game_state.zones
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop("支払い後のGameStateが不整合です")

    return ManaPaymentResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "監査済み支払い評価後の物理マナカードタップ遷移を適用しました",
            source,
        ),
        updated,
        selected_card_ids,
    )
