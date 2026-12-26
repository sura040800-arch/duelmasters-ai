"""Fail-closed preflight for Quaon Gerdo's printed attack ability.

The official card text asks the opponent to choose one of their Elements,
one card in hand, and one card in mana, then put the selected objects on the
bottom of their deck in any order. Rule 316.3 makes every card composing a
selected multi-card Element affected; rules 400.7 and 401.4 govern simultaneous
movement and the owner's chosen bottom-deck order. This module validates the
choices only; movement is handled separately and must remain atomic.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision

SOURCE = (
    "公式カード情報《境界主クゥオーン・ゲルド》攻撃時能力 "
    "/ 総合ゲームルール Ver.1.55 316.3・400.7・401.4"
)


@dataclass(frozen=True)
class QuaonGerdoAttackPlan:
    decision: RuleDecision
    selected_element_instance_id: str | None = None
    selected_hand_instance_id: str | None = None
    selected_mana_instance_id: str | None = None
    bottom_deck_order: tuple[str, ...] = ()
    selected_element_card_instance_ids: tuple[str, ...] = ()
    bottom_deck_card_order: tuple[str, ...] = ()


def plan_quaon_gerdo_attack_ability(
    game_state,
    *,
    opponent_id: str,
    battle_zone_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    selected_element_instance_id: str,
    selected_hand_instance_id: str,
    selected_mana_instance_id: str,
    bottom_deck_order: tuple[str, ...],
    attack_trigger_confirmed: bool,
    official_card_text_checked: bool,
    zone_identities_checked: bool,
    selected_element_type_verified: bool,
    selected_element_composition_id: str | None = None,
    bottom_deck_order_card_instance_ids: tuple[str, ...] | None = None,
) -> QuaonGerdoAttackPlan:
    """Preflight opponent-chosen targets and their chosen bottom-deck order.

    A composed Element is selected by its verified composition ID and
    representative component ID. All its physical components are affected
    under rule 316.3. The affected player supplies the exact order of every
    physical card entering the deck under rule 401.4. No cards are moved here.
    """
    def stop(status: DecisionStatus, reason: str) -> QuaonGerdoAttackPlan:
        return QuaonGerdoAttackPlan(RuleDecision(status, reason, SOURCE))

    if not attack_trigger_confirmed or not official_card_text_checked:
        return stop(DecisionStatus.UNKNOWN, "攻撃時能力の誘発または公式カードテキストを確認できません")
    if not zone_identities_checked:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・手札・マナゾーン・山札の種別が未確認です")
    if not selected_element_type_verified:
        return stop(DecisionStatus.UNKNOWN, "選択カードが公式定義上のエレメント種別であることを確認できません")
    if not isinstance(opponent_id, str) or not opponent_id.strip():
        return stop(DecisionStatus.UNKNOWN, "能力の対象となる相手プレイヤーを確認できません")
    ids = (
        selected_element_instance_id,
        selected_hand_instance_id,
        selected_mana_instance_id,
    )
    if any(not isinstance(value, str) or not value.strip() for value in ids):
        return stop(DecisionStatus.UNKNOWN, "選択された物理カードIDが不明です")
    if len(set(ids)) != 3:
        return stop(DecisionStatus.ILLEGAL, "エレメント・手札・マナから異なる3枚を選ぶ必要があります")
    if (not isinstance(bottom_deck_order, tuple)
            or len(bottom_deck_order) != 3
            or any(not isinstance(value, str) for value in bottom_deck_order)
            or set(bottom_deck_order) != {"element", "hand", "mana"}):
        return stop(DecisionStatus.UNKNOWN, "3つのカードを置く順序が正しく指定されていません")
    if not callable(getattr(game_state, "validate_structure", None)):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しました")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    if any(not isinstance(value, str) or not value.strip() for value in (
        battle_zone_id, hand_zone_id, mana_zone_id, deck_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "必要なゾーンIDを特定できません")
    if len({battle_zone_id, hand_zone_id, mana_zone_id, deck_zone_id}) != 4:
        return stop(DecisionStatus.UNKNOWN, "各ゾーンIDが重複しています")
    battle = zones.get(battle_zone_id)
    hand = zones.get(hand_zone_id)
    mana = zones.get(mana_zone_id)
    deck = zones.get(deck_zone_id)
    if any(zone is None for zone in (battle, hand, mana, deck)):
        return stop(DecisionStatus.UNKNOWN, "必要なゾーンがゲーム状態に存在しません")
    from duelmasters_ai.game.state import ZoneKind
    if (
        battle.kind is not ZoneKind.BATTLE
        or hand.kind is not ZoneKind.HAND
        or mana.kind is not ZoneKind.MANA
        or deck.kind is not ZoneKind.DECK
    ):
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・手札・マナゾーン・山札の公式ゾーン種別が一致しません")
    if hand.owner_id != opponent_id or mana.owner_id != opponent_id or deck.owner_id != opponent_id:
        return stop(DecisionStatus.ILLEGAL, "相手自身の手札・マナゾーン・山札を指定する必要があります")

    locations = {}
    cards = {}
    for zone in game_state.zones:
        for card in zone.cards:
            locations[card.instance_id] = zone.zone_id
            cards[card.instance_id] = card

    expected_locations = (
        (selected_element_instance_id, battle_zone_id),
        (selected_hand_instance_id, hand_zone_id),
        (selected_mana_instance_id, mana_zone_id),
    )
    for instance_id, expected_zone_id in expected_locations:
        card = cards.get(instance_id)
        if card is None or locations.get(instance_id) != expected_zone_id:
            return stop(DecisionStatus.ILLEGAL, "選択カードが指定されたゾーンにありません")
        if card.owner_id != opponent_id:
            return stop(DecisionStatus.ILLEGAL, "選択カードは能力を受ける相手プレイヤー自身のカードである必要があります")

    memberships = tuple(
        composition for composition in game_state.compositions
        if selected_element_instance_id in composition.component_instance_ids
    )
    selected_element_ids = (selected_element_instance_id,)
    if memberships:
        if selected_element_composition_id is None:
            return stop(DecisionStatus.UNKNOWN, "複数カード構成エレメントの選択には構成IDの明示が必要です")
        if len(memberships) != 1 or memberships[0].composition_id != selected_element_composition_id:
            return stop(DecisionStatus.UNKNOWN, "選択カードと構成IDの対応が一意ではありません")
        composition = memberships[0]
        if (
            composition.structure_kind != "dimension_super_creature"
            or composition.controller_id != opponent_id
            or not isinstance(composition.component_instance_ids, tuple)
            or not composition.component_instance_ids
            or len(composition.component_instance_ids) != len(set(composition.component_instance_ids))
        ):
            return stop(DecisionStatus.UNKNOWN, "選択された複数カードエレメントの構成・コントローラーを検証できません")
        if any(
            locations.get(member_id) != battle_zone_id
            or member_id not in cards
            or cards[member_id].owner_id != opponent_id
            for member_id in composition.component_instance_ids
        ):
            return stop(DecisionStatus.UNKNOWN, "選択エレメントの構成カード全てが相手のバトルゾーンにありません")
        selected_element_ids = composition.component_instance_ids
        expected_bottom_ids = set(selected_element_ids) | {
            selected_hand_instance_id, selected_mana_instance_id,
        }
        if (
            not isinstance(bottom_deck_order_card_instance_ids, tuple)
            or any(not isinstance(value, str) or not value.strip()
                   for value in bottom_deck_order_card_instance_ids)
            or len(bottom_deck_order_card_instance_ids) != len(expected_bottom_ids)
            or set(bottom_deck_order_card_instance_ids) != expected_bottom_ids
        ):
            return stop(DecisionStatus.UNKNOWN, "合体エレメント全構成カードと手札・マナの全カードを含む山札下順序が必要です")
        resolved_bottom_order = bottom_deck_order_card_instance_ids
    else:
        if selected_element_composition_id is not None:
            return stop(DecisionStatus.UNKNOWN, "指定された構成IDに対応する複数カードエレメントがありません")
        if bottom_deck_order_card_instance_ids is not None:
            if (
                not isinstance(bottom_deck_order_card_instance_ids, tuple)
                or len(bottom_deck_order_card_instance_ids) != 3
                or set(bottom_deck_order_card_instance_ids) != set(ids)
            ):
                return stop(DecisionStatus.UNKNOWN, "通常エレメントの山札下順序が選択3枚と一致しません")
            resolved_bottom_order = bottom_deck_order_card_instance_ids
        else:
            role_to_id = {
                "element": selected_element_instance_id,
                "hand": selected_hand_instance_id,
                "mana": selected_mana_instance_id,
            }
            resolved_bottom_order = tuple(role_to_id[role] for role in bottom_deck_order)

    return QuaonGerdoAttackPlan(
        RuleDecision(
            DecisionStatus.LEGAL,
            "エレメント・手札・マナの選択と、山札下へ置く全物理カードの順序を検証しました。カード移動は別処理です",
            SOURCE,
        ),
        selected_element_instance_id,
        selected_hand_instance_id,
        selected_mana_instance_id,
        bottom_deck_order,
        selected_element_ids,
        resolved_bottom_order,
    )


@dataclass(frozen=True)
class QuaonGerdoAttackResolution:
    decision: RuleDecision
    game_state: object


def resolve_quaon_gerdo_attack_ability(
    game_state,
    *,
    opponent_id: str,
    battle_zone_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    selected_element_instance_id: str,
    selected_hand_instance_id: str,
    selected_mana_instance_id: str,
    bottom_deck_order: tuple[str, ...],
    attack_trigger_confirmed: bool,
    official_card_text_checked: bool,
    zone_identities_checked: bool,
    selected_element_type_verified: bool,
    effect_resolution_complete: bool,
    destination_rule_checked: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    selected_element_composition_id: str | None = None,
    bottom_deck_order_card_instance_ids: tuple[str, ...] | None = None,
) -> QuaonGerdoAttackResolution:
    """Resolve the supported three-ordinary-card case atomically.

    All choices and the order are supplied by the affected opponent. This
    wrapper does not discover triggers, evaluate replacements, or handle
    compositions/attachments; those cases stop without changing the state.
    """
    from .card_resolution import move_three_cards_to_deck_bottom_simultaneously

    def stop(status, reason):
        return QuaonGerdoAttackResolution(RuleDecision(status, reason, SOURCE), game_state)

    if not effect_resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "攻撃時能力の選択・順序決定が完了していません")

    plan = plan_quaon_gerdo_attack_ability(
        game_state,
        opponent_id=opponent_id,
        battle_zone_id=battle_zone_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        deck_zone_id=deck_zone_id,
        selected_element_instance_id=selected_element_instance_id,
        selected_hand_instance_id=selected_hand_instance_id,
        selected_mana_instance_id=selected_mana_instance_id,
        bottom_deck_order=bottom_deck_order,
        attack_trigger_confirmed=attack_trigger_confirmed,
        official_card_text_checked=official_card_text_checked,
        zone_identities_checked=zone_identities_checked,
        selected_element_type_verified=selected_element_type_verified,
        selected_element_composition_id=selected_element_composition_id,
        bottom_deck_order_card_instance_ids=bottom_deck_order_card_instance_ids,
    )
    if plan.decision.status is not DecisionStatus.LEGAL:
        return QuaonGerdoAttackResolution(plan.decision, game_state)
    if len(plan.selected_element_card_instance_ids) > 1:
        from .card_resolution import move_composed_element_and_two_cards_to_deck_bottom
        moved_composition = move_composed_element_and_two_cards_to_deck_bottom(
            game_state,
            player_id=opponent_id,
            composition_id=selected_element_composition_id,
            representative_element_instance_id=selected_element_instance_id,
            battle_zone_id=battle_zone_id,
            hand_card_instance_id=selected_hand_instance_id,
            hand_zone_id=hand_zone_id,
            mana_card_instance_id=selected_mana_instance_id,
            mana_zone_id=mana_zone_id,
            deck_zone_id=deck_zone_id,
            bottom_order_card_instance_ids=plan.bottom_deck_card_order,
            resolution_complete=True,
            destination_rule_checked=destination_rule_checked,
            movement_authorization_checked=True,
            movement_authorized=True,
            replacement_effects_checked=replacement_effects_checked,
            no_replacement_applies=no_replacement_applies,
            zone_identities_checked=zone_identities_checked,
        )
        return QuaonGerdoAttackResolution(
            moved_composition.decision, moved_composition.game_state
        )
    if len(plan.selected_element_card_instance_ids) != 1:
        return stop(DecisionStatus.UNKNOWN, "選択エレメントの構成カードを確認できません")

    ordered_ids = plan.bottom_deck_card_order
    moved = move_three_cards_to_deck_bottom_simultaneously(
        game_state,
        player_id=opponent_id,
        card_source_pairs=(
            (selected_element_instance_id, battle_zone_id),
            (selected_hand_instance_id, hand_zone_id),
            (selected_mana_instance_id, mana_zone_id),
        ),
        deck_zone_id=deck_zone_id,
        bottom_order_card_instance_ids=ordered_ids,
        resolution_complete=True,
        destination_rule_checked=destination_rule_checked,
        movement_authorization_checked=True,
        movement_authorized=True,
        replacement_effects_checked=replacement_effects_checked,
        no_replacement_applies=no_replacement_applies,
        zone_identities_checked=zone_identities_checked,
    )
    return QuaonGerdoAttackResolution(moved.decision, moved.game_state)


@dataclass(frozen=True)
class QueuedQuaonGerdoAttackResolution:
    """One declared trigger, its atomic game-state result, and updated queue."""
    decision: RuleDecision
    game_state: object
    queue: object


def resolve_declared_quaon_gerdo_attack_trigger(
    game_state,
    trigger_queue,
    *,
    trigger_id: str,
    declaring_player_id: str,
    turn_player_id: str,
    non_turn_player_id: str,
    opponent_id: str,
    battle_zone_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    selected_element_instance_id: str,
    selected_hand_instance_id: str,
    selected_mana_instance_id: str,
    bottom_deck_order: tuple[str, ...],
    destination_rule_checked: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    selected_element_composition_id: str | None = None,
    bottom_deck_order_card_instance_ids: tuple[str, ...] | None = None,
) -> QueuedQuaonGerdoAttackResolution:
    """Declare and resolve the queued Quaon Gerdo trigger without losing queue state.

    The trigger must already have been created by the declaration-backed
    attack collector. The affected opponent supplies the three choices and
    the complete bottom-deck order. A failed or unknown resolution leaves the
    game state unchanged and leaves the trigger declared for safe retry.
    """
    from .triggers import TriggerQueue, TriggerStatus

    def stop(decision, queue):
        return QueuedQuaonGerdoAttackResolution(decision, game_state, queue)

    if not isinstance(trigger_queue, TriggerQueue):
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "誘発待機キューを検証できません", SOURCE),
            trigger_queue,
        )
    if not isinstance(trigger_id, str) or not trigger_id.strip():
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "誘発能力IDを特定できません", SOURCE),
            trigger_queue,
        )
    matches = tuple(item for item in trigger_queue.triggers if item.trigger_id == trigger_id)
    if len(matches) != 1:
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "対象の誘発能力がキュー内で一意ではありません", SOURCE),
            trigger_queue,
        )
    trigger = matches[0]
    if trigger.source_card_id != selected_element_composition_id:
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "誘発元と解決対象の合体エレメントが一致しません", SOURCE),
            trigger_queue,
        )
    if trigger.controller_id != turn_player_id:
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃時能力のコントローラーがターンプレイヤーと一致しません", SOURCE),
            trigger_queue,
        )

    queue = trigger_queue
    if trigger.status is TriggerStatus.PENDING:
        queue, declaration_decision = queue.declare_in_turn_player_order(
            trigger_id,
            declaring_player_id=declaring_player_id,
            turn_player_id=turn_player_id,
            non_turn_player_id=non_turn_player_id,
        )
        if declaration_decision.status is not DecisionStatus.LEGAL:
            return stop(declaration_decision, trigger_queue)
    elif trigger.status is not TriggerStatus.DECLARED:
        return stop(
            RuleDecision(DecisionStatus.UNKNOWN, "対象の誘発能力は解決可能な待機状態ではありません", SOURCE),
            trigger_queue,
        )

    resolved = resolve_quaon_gerdo_attack_ability(
        game_state,
        opponent_id=opponent_id,
        battle_zone_id=battle_zone_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        deck_zone_id=deck_zone_id,
        selected_element_instance_id=selected_element_instance_id,
        selected_hand_instance_id=selected_hand_instance_id,
        selected_mana_instance_id=selected_mana_instance_id,
        bottom_deck_order=bottom_deck_order,
        attack_trigger_confirmed=True,
        official_card_text_checked=True,
        zone_identities_checked=True,
        selected_element_type_verified=True,
        effect_resolution_complete=True,
        destination_rule_checked=destination_rule_checked,
        replacement_effects_checked=replacement_effects_checked,
        no_replacement_applies=no_replacement_applies,
        selected_element_composition_id=selected_element_composition_id,
        bottom_deck_order_card_instance_ids=bottom_deck_order_card_instance_ids,
    )
    if resolved.decision.status is not DecisionStatus.LEGAL:
        return QueuedQuaonGerdoAttackResolution(resolved.decision, game_state, queue)

    completed_queue, completion_decision = queue.mark_resolved(trigger_id)
    if completion_decision.status is not DecisionStatus.LEGAL:
        # Do not expose a moved state if its trigger cannot be closed consistently.
        return QueuedQuaonGerdoAttackResolution(completion_decision, game_state, queue)
    return QueuedQuaonGerdoAttackResolution(
        resolved.decision, resolved.game_state, completed_queue
    )
