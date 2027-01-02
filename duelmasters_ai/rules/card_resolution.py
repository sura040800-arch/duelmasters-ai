"""Verified, explicit card-zone movement after a completed resolution.

The caller must determine the correct destination from the official rules and
card text. This module never guesses whether a card belongs in the battle,
graveyard, mana, or another zone.
"""
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from duelmasters_ai.game.state import ZoneKind
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55: カードの実行後の処理（移動先は個別ルール確認必須）"


@dataclass(frozen=True)
class CardMoveResult:
    decision: RuleDecision
    game_state: "GameState"


def move_resolved_card(
    game_state: "GameState",
    *,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    destination_zone_id: str,
    resolution_complete: bool,
    destination_rule_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    destination_tapped: bool,
) -> CardMoveResult:
    """Move exactly one resolved card, only after its destination is verified."""
    from duelmasters_ai.game.state import GameState, ZoneState

    def stop(status, reason):
        return CardMoveResult(RuleDecision(status, reason, SOURCE), game_state)

    flags = (
        resolution_complete, destination_rule_checked,
        movement_authorization_checked, movement_authorized, destination_tapped,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "解決・移動先・移動権限・タップ状態の確認値が不正です")
    if not resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "カードの効果解決が完了していません")
    if not destination_rule_checked:
        return stop(DecisionStatus.UNKNOWN, "カード種類・効果・置換効果から移動先を確認できていません")
    if not movement_authorization_checked:
        return stop(DecisionStatus.UNKNOWN, "そのカードを移動させる権限・効果を確認できていません")
    if not movement_authorized:
        return stop(DecisionStatus.ILLEGAL, "カード移動を行う権限または効果がありません")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, card_instance_id, source_zone_id, destination_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・カード・ゾーンを特定できません")
    if source_zone_id == destination_zone_id:
        return stop(DecisionStatus.UNKNOWN, "移動元と移動先が同一です")

    if not isinstance(game_state, GameState):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))

    zones = {z.zone_id: z for z in game_state.zones}
    source = zones.get(source_zone_id)
    destination = zones.get(destination_zone_id)
    if source is None or destination is None:
        return stop(DecisionStatus.UNKNOWN, "移動元または移動先ゾーンを特定できません")
    if source.kind is None or destination.kind is None:
        return stop(DecisionStatus.UNKNOWN, "移動元・移動先の公式ゾーン種別が未確認です")
    if source.kind is ZoneKind.ABYSS and destination.kind is not ZoneKind.ABYSS:
        return stop(DecisionStatus.ILLEGAL, "深淵ゾーンのカードは同じゲーム中に他のゾーンへ移動できません（410.4）")

    matches = [card for card in source.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "カードが指定した移動元ゾーンに存在しません")
    card = matches[0]
    # A single-card mover cannot safely detach a component from a
    # multi-card permanent or an attached-card relationship. Such moves need
    # a dedicated simultaneous-movement resolver with verified rule facts.
    if any(card_instance_id in composition.component_instance_ids
           for composition in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN,
                    "複数カード構成の一部です。構成全体を扱う専用移動処理が必要です")
    if any(card_instance_id in (item.castle_instance_id, item.shield_instance_id)
           for item in game_state.castle_fortifications):
        return stop(DecisionStatus.UNKNOWN,
                    "城で要塞化されたシールドです。S・トリガー処理後の専用移動処理が必要です")
    if any(card_instance_id in (item.weapon_instance_id, item.host_instance_id)
           for item in game_state.weapon_attachments):
        return stop(DecisionStatus.UNKNOWN,
                    "ドラグハート・ウエポンの装備関係に含まれています。専用の離脱・状況起因処理が必要です")
    if any(card_instance_id in (attachment.aura_instance_id, attachment.host_instance_id)
           for attachment in game_state.aura_attachments):
        return stop(DecisionStatus.UNKNOWN,
                    "オーラ装着関係に含まれています。同時移動を扱う専用処理が必要です")
    if any(c.instance_id == card_instance_id for c in destination.cards):
        return stop(DecisionStatus.UNKNOWN, "移動先に同じカードインスタンスが既に存在します")

    moved = replace(card, tapped=destination_tapped)
    new_source = replace(source, cards=tuple(c for c in source.cards if c.instance_id != card_instance_id))
    new_destination = replace(destination, cards=destination.cards + (moved,))
    new_zones = tuple(
        new_source if z.zone_id == source_zone_id else
        new_destination if z.zone_id == destination_zone_id else z
        for z in game_state.zones
    )
    # Preserve all unrelated state fields (including Weapon attachments,
    # card faces, and future state extensions) while ending only the Crossgear
    # relation affected by this movement.
    updated = replace(
        game_state,
        zones=new_zones,
        revision=game_state.revision + 1,
        crossgear_attachments=tuple(
            attachment for attachment in game_state.crossgear_attachments
            if card_instance_id not in (
                attachment.crossgear_instance_id, attachment.host_instance_id
            )
        ),
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "移動後のゲーム状態が不整合です")
    return CardMoveResult(
        RuleDecision(DecisionStatus.LEGAL, "確認済みの移動先へカードを移動しました", SOURCE),
        updated,
    )



@dataclass(frozen=True)
class SimultaneousBottomDeckResult:
    decision: RuleDecision
    game_state: "GameState"


def move_three_cards_to_deck_bottom_simultaneously(
    game_state: "GameState",
    *,
    player_id: str,
    card_source_pairs: tuple[tuple[str, str], ...],
    deck_zone_id: str,
    bottom_order_card_instance_ids: tuple[str, ...],
    resolution_complete: bool,
    destination_rule_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    zone_identities_checked: bool,
) -> SimultaneousBottomDeckResult:
    """Atomically move three verified ordinary cards to one deck's bottom.

    Deck index 0 is the top. The selected bottom order is appended after the
    existing cards. This commit step refuses modeled compositions and
    attachments; it does not evaluate replacement effects itself.
    """
    from dataclasses import replace
    from duelmasters_ai.game.state import GameState

    source = "総合ゲームルール Ver.1.55: 400.7 / 401.4"

    def stop(status, reason):
        return SimultaneousBottomDeckResult(RuleDecision(status, reason, source), game_state)

    flags = (
        resolution_complete, destination_rule_checked,
        movement_authorization_checked, movement_authorized,
        replacement_effects_checked, no_replacement_applies, zone_identities_checked,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "解決・移動先・移動権限・置換効果・ゾーン確認値が不正です")
    if not resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "能力解決が完了していません")
    if not destination_rule_checked or not zone_identities_checked:
        return stop(DecisionStatus.UNKNOWN, "移動先・ゾーン種別の公式確認が完了していません")
    if not movement_authorization_checked or not replacement_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "移動権限または置換効果の確認が未完了です")
    if not movement_authorized:
        return stop(DecisionStatus.ILLEGAL, "カード移動が許可されていません")
    if not no_replacement_applies:
        return stop(DecisionStatus.UNKNOWN, "置換効果が適用される、または適用有無を確定できないため停止します")
    if not isinstance(player_id, str) or not player_id.strip():
        return stop(DecisionStatus.UNKNOWN, "カード所有者を特定できません")
    if not isinstance(deck_zone_id, str) or not deck_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "移動先の山札を特定できません")
    if not isinstance(card_source_pairs, tuple) or len(card_source_pairs) != 3:
        return stop(DecisionStatus.UNKNOWN, "移動元カードとゾーンの組が3組必要です")
    if not isinstance(bottom_order_card_instance_ids, tuple) or len(bottom_order_card_instance_ids) != 3:
        return stop(DecisionStatus.UNKNOWN, "山札下へ置く3枚の順序が必要です")
    if any(not isinstance(pair, tuple) or len(pair) != 2
           or any(not isinstance(value, str) or not value.strip() for value in pair)
           for pair in card_source_pairs):
        return stop(DecisionStatus.UNKNOWN, "カードIDまたは移動元ゾーンIDが不正です")
    card_ids = tuple(pair[0] for pair in card_source_pairs)
    source_zone_ids = tuple(pair[1] for pair in card_source_pairs)
    if len(set(card_ids)) != 3:
        return stop(DecisionStatus.ILLEGAL, "異なる物理カード3枚を指定する必要があります")
    if len(set(source_zone_ids)) != 3 or deck_zone_id in source_zone_ids:
        return stop(DecisionStatus.UNKNOWN, "移動元3ゾーンと移動先山札はそれぞれ別である必要があります")
    if (any(not isinstance(value, str) or not value.strip()
            for value in bottom_order_card_instance_ids)
            or len(set(bottom_order_card_instance_ids)) != 3
            or set(bottom_order_card_instance_ids) != set(card_ids)):
        return stop(DecisionStatus.UNKNOWN, "山札下への順序が指定した3枚と一致しません")
    if not isinstance(game_state, GameState):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    destination = zones.get(deck_zone_id)
    if destination is None:
        return stop(DecisionStatus.UNKNOWN, "移動先の山札が存在しません")
    if destination.kind is not ZoneKind.DECK:
        return stop(DecisionStatus.UNKNOWN, "移動先が公式ゾーン種別 DECK ではありません")
    if destination.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "移動先はカード所有者自身の山札ではありません")

    selected_cards = {}
    for card_id, source_zone_id in card_source_pairs:
        zone = zones.get(source_zone_id)
        if zone is None:
            return stop(DecisionStatus.UNKNOWN, "移動元ゾーンが存在しません")
        if zone.kind is None:
            return stop(DecisionStatus.UNKNOWN, "移動元の公式ゾーン種別が未確認です")
        if zone.kind is ZoneKind.ABYSS:
            return stop(DecisionStatus.ILLEGAL, "深淵ゾーンのカードは同じゲーム中に他のゾーンへ移動できません（410.4）")
        matches = [card for card in zone.cards if card.instance_id == card_id]
        if len(matches) != 1:
            return stop(DecisionStatus.ILLEGAL, "指定カードが指定した移動元ゾーンにありません")
        card = matches[0]
        if card.owner_id != player_id:
            return stop(DecisionStatus.ILLEGAL, "移動対象カードの所有者が一致しません")
        if card.current_face_id is not None:
            return stop(DecisionStatus.UNKNOWN, "面の状態を持つカードのゾーン移動後の特性処理は未確認です")
        selected_cards[card_id] = replace(
            card, tapped=False, physical_orientation="vertical"
        )

    selected = set(card_ids)
    for composition in game_state.compositions:
        if selected & set(composition.component_instance_ids):
            return stop(DecisionStatus.UNKNOWN, "複数カード構成が含まれるため専用の離脱処理が必要です")
    for relation in game_state.castle_fortifications:
        if selected & {relation.castle_instance_id, relation.shield_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "城・要塞化シールドの関係が含まれるため専用処理が必要です")
    for relation in game_state.weapon_attachments:
        if selected & {relation.weapon_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "ドラグハート・ウエポンの装備関係が含まれるため専用処理が必要です")
    for relation in game_state.aura_attachments:
        if selected & {relation.aura_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "オーラ装着関係が含まれるため専用処理が必要です")
    for relation in game_state.crossgear_attachments:
        if selected & {relation.crossgear_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "クロスギアのクロス関係が含まれるため専用処理が必要です")

    replacements = {}
    for zone_id in source_zone_ids:
        zone = zones[zone_id]
        moved_ids = {card_id for card_id, source_id in card_source_pairs if source_id == zone_id}
        replacements[zone_id] = replace(
            zone, cards=tuple(card for card in zone.cards if card.instance_id not in moved_ids)
        )
    ordered_cards = tuple(selected_cards[card_id] for card_id in bottom_order_card_instance_ids)
    replacements[deck_zone_id] = replace(destination, cards=destination.cards + ordered_cards)
    new_zones = tuple(replacements.get(zone.zone_id, zone) for zone in game_state.zones)
    updated = replace(game_state, zones=new_zones, revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "同時移動後のゲーム状態が不整合です")
    return SimultaneousBottomDeckResult(
        RuleDecision(DecisionStatus.LEGAL, "確認済みの3枚を同時に移動し、指定順で山札の下へ置きました", source),
        updated,
    )


@dataclass(frozen=True)
class ComposedElementBottomDeckResult:
    decision: RuleDecision
    game_state: "GameState"


def move_composed_element_and_two_cards_to_deck_bottom(
    game_state: "GameState",
    *,
    player_id: str,
    composition_id: str,
    representative_element_instance_id: str,
    battle_zone_id: str,
    hand_card_instance_id: str,
    hand_zone_id: str,
    mana_card_instance_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    bottom_order_card_instance_ids: tuple[str, ...],
    resolution_complete: bool,
    destination_rule_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    zone_identities_checked: bool,
) -> ComposedElementBottomDeckResult:
    """Atomically move every card of one selected Element plus hand/mana cards.

    Rule 316.3 applies an Element selection to all cards composing it;
    400.7 moves all cards simultaneously; 401.4 lets the owner choose
    the order of all cards placed on the same deck bottom. This function
    performs only the final atomic state transition after caller-verified
    resolution, movement permission, and replacement-effect checks.
    """
    from duelmasters_ai.game.state import GameState

    source_rule = (
        "総合ゲームルール Ver.1.55 316.3・400.7・401.4"
    )

    def stop(status, reason):
        return ComposedElementBottomDeckResult(
            RuleDecision(status, reason, source_rule), game_state
        )

    flags = (
        resolution_complete, destination_rule_checked,
        movement_authorization_checked, movement_authorized,
        replacement_effects_checked, no_replacement_applies,
        zone_identities_checked,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "解決・移動権限・置換効果・ゾーン確認値が不正です")
    if not resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "能力解決が完了していません")
    if not destination_rule_checked or not movement_authorization_checked or not zone_identities_checked:
        return stop(DecisionStatus.UNKNOWN, "移動先・移動権限・ゾーン種別の確認が未完了です")
    if not movement_authorized:
        return stop(DecisionStatus.ILLEGAL, "カード移動が許可されていません")
    if not replacement_effects_checked or not no_replacement_applies:
        return stop(DecisionStatus.UNKNOWN, "置換効果が適用される、または適用有無を確定できません")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, composition_id, representative_element_instance_id,
        battle_zone_id, hand_card_instance_id, hand_zone_id,
        mana_card_instance_id, mana_zone_id, deck_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・構成・カード・ゾーンIDを特定できません")
    if len({battle_zone_id, hand_zone_id, mana_zone_id, deck_zone_id}) != 4:
        return stop(DecisionStatus.UNKNOWN, "移動元と移動先のゾーンIDが重複しています")
    if hand_card_instance_id == mana_card_instance_id:
        return stop(DecisionStatus.ILLEGAL, "手札とマナから異なるカードを選ぶ必要があります")
    if not isinstance(game_state, GameState):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "移動前のゲーム状態が不整合です")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    battle = zones.get(battle_zone_id)
    hand = zones.get(hand_zone_id)
    mana = zones.get(mana_zone_id)
    deck = zones.get(deck_zone_id)
    if any(zone is None for zone in (battle, hand, mana, deck)):
        return stop(DecisionStatus.UNKNOWN, "必要なゾーンが存在しません")
    if (
        battle.kind is not ZoneKind.BATTLE
        or hand.kind is not ZoneKind.HAND
        or mana.kind is not ZoneKind.MANA
        or deck.kind is not ZoneKind.DECK
    ):
        return stop(DecisionStatus.UNKNOWN, "移動元・移動先の公式ゾーン種別が一致しません")
    if (
        battle.owner_id not in (None, player_id)
        or hand.owner_id != player_id
        or mana.owner_id != player_id
        or deck.owner_id != player_id
    ):
        return stop(DecisionStatus.ILLEGAL, "選択カードと山札の所有者が一致しません")

    compositions = tuple(
        item for item in game_state.compositions
        if item.composition_id == composition_id
    )
    if len(compositions) != 1:
        return stop(DecisionStatus.UNKNOWN, "選択されたエレメント構成を一意に確認できません")
    composition = compositions[0]
    if (
        composition.structure_kind != "dimension_super_creature"
        or composition.controller_id != player_id
        or representative_element_instance_id not in composition.component_instance_ids
        or not composition.component_instance_ids
        or len(composition.component_instance_ids) != len(set(composition.component_instance_ids))
    ):
        return stop(DecisionStatus.UNKNOWN, "選択された複数カードエレメントの構成・コントローラーが不正です")

    element_ids = composition.component_instance_ids
    all_ids = element_ids + (hand_card_instance_id, mana_card_instance_id)
    if len(all_ids) != len(set(all_ids)):
        return stop(DecisionStatus.ILLEGAL, "エレメント・手札・マナの選択カードが重複しています")
    if (
        not isinstance(bottom_order_card_instance_ids, tuple)
        or any(not isinstance(value, str) or not value.strip()
               for value in bottom_order_card_instance_ids)
        or len(bottom_order_card_instance_ids) != len(all_ids)
        or set(bottom_order_card_instance_ids) != set(all_ids)
    ):
        return stop(DecisionStatus.UNKNOWN, "山札下の順序に構成カード全てと手札・マナの2枚が必要です")

    locations = {}
    card_lookup = {}
    for zone in game_state.zones:
        for card in zone.cards:
            locations[card.instance_id] = zone.zone_id
            card_lookup[card.instance_id] = card

    expected = (
        *((instance_id, battle_zone_id) for instance_id in element_ids),
        (hand_card_instance_id, hand_zone_id),
        (mana_card_instance_id, mana_zone_id),
    )
    moved_cards = {}
    for instance_id, expected_zone in expected:
        card = card_lookup.get(instance_id)
        if card is None or locations.get(instance_id) != expected_zone:
            return stop(DecisionStatus.ILLEGAL, "移動対象カードが指定されたゾーンにありません")
        if card.owner_id != player_id:
            return stop(DecisionStatus.ILLEGAL, "移動対象カードの所有者が一致しません")
        if card.current_face_id is not None:
            return stop(DecisionStatus.UNKNOWN, "ゾーン移動時の現在面リセット規則を確認できないカードが含まれています")
        moved_cards[instance_id] = replace(
            card, tapped=False, physical_orientation="vertical"
        )

    selected = set(all_ids)
    for relation in game_state.castle_fortifications:
        if selected & {relation.castle_instance_id, relation.shield_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "城・要塞化シールド関係が含まれるため専用処理が必要です")
    for relation in game_state.weapon_attachments:
        if selected & {relation.weapon_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "ドラグハート・ウエポン装備関係が含まれるため専用処理が必要です")
    for relation in game_state.aura_attachments:
        if selected & {relation.aura_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "オーラ装着関係が含まれるため専用処理が必要です")
    for relation in game_state.crossgear_attachments:
        if selected & {relation.crossgear_instance_id, relation.host_instance_id}:
            return stop(DecisionStatus.UNKNOWN, "クロスギア装着関係が含まれるため専用処理が必要です")

    replacements = {}
    for source_zone_id, moved_ids in (
        (battle_zone_id, set(element_ids)),
        (hand_zone_id, {hand_card_instance_id}),
        (mana_zone_id, {mana_card_instance_id}),
    ):
        source_zone = zones[source_zone_id]
        replacements[source_zone_id] = replace(
            source_zone,
            cards=tuple(card for card in source_zone.cards if card.instance_id not in moved_ids),
        )
    if any(card.instance_id in deck.cards for card in moved_cards.values()):
        return stop(DecisionStatus.UNKNOWN, "山札に移動対象カードが既に存在しています")
    ordered_cards = tuple(moved_cards[item] for item in bottom_order_card_instance_ids)
    replacements[deck_zone_id] = replace(deck, cards=deck.cards + ordered_cards)
    updated = replace(
        game_state,
        zones=tuple(replacements.get(zone.zone_id, zone) for zone in game_state.zones),
        compositions=tuple(
            item for item in game_state.compositions
            if item.composition_id != composition_id
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "複数カード同時移動後のゲーム状態が不整合です")
    return ComposedElementBottomDeckResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "構成エレメント全カードと手札・マナのカードを同時に山札下へ移動しました",
            source_rule,
        ),
        updated,
    )


@dataclass(frozen=True)
class ShieldBreakMovementResult:
    decision: RuleDecision
    game_state: "GameState"
    # Rule 509.5c: physically Shield -> Graveyard, but event semantics are
    # treated as a discard from hand for downstream triggered abilities.
    discarded_from_hand_card_instance_ids: tuple[str, ...] = ()


def move_broken_shields_after_declarations(
    game_state: "GameState", *, defender_id: str, shield_zone_id: str,
    hand_zone_id: str, graveyard_zone_id: str,
    selected_shield_instance_ids: tuple[str, ...],
    destination_by_shield: tuple[tuple[str, str], ...],
    s_back_shield_instance_ids: tuple[str, ...],
    s_back_declarations_verified: bool,
    expected_state_revision: int, declarations_complete: bool,
    replacement_effects_checked: bool, no_unresolved_replacement: bool,
    zone_identities_checked: bool,
) -> ShieldBreakMovementResult:
    """Atomically move broken shields after 509.5a-c declarations.

    Destination may be hand, or graveyard for a separately verified S-Back.
    This does not discover card abilities or perform the later Sabaki Z step.
    """
    from duelmasters_ai.game.state import GameState
    source = "総合ゲームルール Ver.1.55 509.5a-509.5d"

    def stop(status, reason):
        return ShieldBreakMovementResult(RuleDecision(status, reason, source), game_state)

    # Ver.1.55 509.5a-509.5d: caller acknowledgements are not trusted
    # provenance. The integration-owned SHIELD_MOVE evaluator is not yet
    # registered, so this live GameState transition must remain fail-closed.
    # Keep the legacy signature for compatibility, but never let its booleans
    # authorize movement.
    return stop(
        DecisionStatus.UNKNOWN,
        "統合担当の正式なSHIELD_MOVE評価証拠が未接続です。呼び出し側の確認値だけではシールドを移動できません",
    )

    flags = (declarations_complete, replacement_effects_checked,
             no_unresolved_replacement, zone_identities_checked,
             s_back_declarations_verified)
    if any(type(x) is not bool for x in flags):
        return stop(DecisionStatus.UNKNOWN, "宣言・置換効果・ゾーン確認値が不正です")
    if not declarations_complete:
        return stop(DecisionStatus.ILLEGAL, "シールド由来能力の宣言が完了していません")
    if not replacement_effects_checked or not zone_identities_checked:
        return stop(DecisionStatus.UNKNOWN, "置換効果またはゾーン種別の確認が未完了です")
    if not no_unresolved_replacement:
        return stop(DecisionStatus.UNKNOWN, "未処理または未確定の置換効果があります")
    if type(expected_state_revision) is not int or expected_state_revision < 0:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態revisionが不正です")
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "移動前のゲーム状態を検証できません")
    if game_state.revision != expected_state_revision:
        return stop(DecisionStatus.UNKNOWN, "宣言後にゲーム状態が変化しています")
    if not all(isinstance(x, str) and x.strip() for x in
               (defender_id, shield_zone_id, hand_zone_id, graveyard_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "プレイヤーまたはゾーンIDが不正です")
    if len({shield_zone_id, hand_zone_id, graveyard_zone_id}) != 3:
        return stop(DecisionStatus.UNKNOWN, "シールド・手札・墓地ゾーンは別々である必要があります")
    if (not isinstance(selected_shield_instance_ids, tuple)
        or not selected_shield_instance_ids
        or any(not isinstance(x, str) or not x.strip() for x in selected_shield_instance_ids)
        or len(set(selected_shield_instance_ids)) != len(selected_shield_instance_ids)):
        return stop(DecisionStatus.UNKNOWN, "ブレイク対象シールドIDが不正または重複しています")
    if (not isinstance(destination_by_shield, tuple)
        or any(not isinstance(p, tuple) or len(p) != 2
               or any(not isinstance(x, str) or not x.strip() for x in p)
               for p in destination_by_shield)
        or len(destination_by_shield) != len(selected_shield_instance_ids)
        or len({p[0] for p in destination_by_shield}) != len(destination_by_shield)
        or {p[0] for p in destination_by_shield} != set(selected_shield_instance_ids)
        or any(p[1] not in (hand_zone_id, graveyard_zone_id) for p in destination_by_shield)):
        return stop(DecisionStatus.UNKNOWN, "各ブレイクシールドに手札または墓地への移動先を一つずつ指定してください")
    if (not isinstance(s_back_shield_instance_ids, tuple)
        or any(not isinstance(x, str) or not x.strip() for x in s_back_shield_instance_ids)
        or len(set(s_back_shield_instance_ids)) != len(s_back_shield_instance_ids)
        or not set(s_back_shield_instance_ids).issubset(set(selected_shield_instance_ids))):
        return stop(DecisionStatus.UNKNOWN, "S・バックを宣言したシールドIDが不正です")
    graveyard_destinations = {card_id for card_id, dest_id in destination_by_shield
                              if dest_id == graveyard_zone_id}
    if graveyard_destinations != set(s_back_shield_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "墓地へ移動するシールドと、確認済みS・バック宣言の対象が一致しません")

    zones = {z.zone_id: z for z in game_state.zones}
    shield, hand, grave = (zones.get(shield_zone_id), zones.get(hand_zone_id),
                           zones.get(graveyard_zone_id))
    if any(z is None for z in (shield, hand, grave)):
        return stop(DecisionStatus.UNKNOWN, "シールド・手札・墓地ゾーンが揃っていません")
    if shield.kind is not ZoneKind.SHIELD or hand.kind is not ZoneKind.HAND or grave.kind is not ZoneKind.GRAVEYARD:
        return stop(DecisionStatus.UNKNOWN, "ゾーンの公式種別が一致しません")
    if shield.owner_id not in (None, defender_id) or hand.owner_id != defender_id or grave.owner_id != defender_id:
        return stop(DecisionStatus.ILLEGAL, "移動元・移動先ゾーンの所有者が防御プレイヤーと一致しません")

    cards = {c.instance_id: c for c in shield.cards}
    selected = set(selected_shield_instance_ids)
    if not selected.issubset(cards):
        return stop(DecisionStatus.ILLEGAL, "ブレイク対象カードがシールドゾーンに存在しません")
    if any(cards[x].owner_id != defender_id for x in selected):
        return stop(DecisionStatus.ILLEGAL, "ブレイク対象シールドの所有者が一致しません")
    if any(selected & set(x.component_instance_ids) for x in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成に属するシールドは専用処理が必要です")
    if any(selected & {x.castle_instance_id, x.shield_instance_id} for x in game_state.castle_fortifications):
        return stop(DecisionStatus.UNKNOWN, "城で要塞化されたシールドは専用処理が必要です")
    if any(selected & {x.weapon_instance_id, x.host_instance_id} for x in game_state.weapon_attachments):
        return stop(DecisionStatus.UNKNOWN, "装備関係に属するカードは専用処理が必要です")
    if any(selected & {x.aura_instance_id, x.host_instance_id} for x in game_state.aura_attachments):
        return stop(DecisionStatus.UNKNOWN, "オーラ関係に属するカードは専用処理が必要です")
    if any(selected & {x.crossgear_instance_id, x.host_instance_id} for x in game_state.crossgear_attachments):
        return stop(DecisionStatus.UNKNOWN, "クロスギア関係に属するカードは専用処理が必要です")

    dest_cards = {hand_zone_id: list(hand.cards), graveyard_zone_id: list(grave.cards)}
    for card_id, dest_id in destination_by_shield:
        card = cards[card_id]
        if card.current_face_id is not None:
            return stop(DecisionStatus.UNKNOWN, "現在面を持つカードのゾーン移動後処理が未確認です")
        if any(c.instance_id == card_id for c in dest_cards[dest_id]):
            return stop(DecisionStatus.UNKNOWN, "移動先に同じカードインスタンスが存在します")
        dest_cards[dest_id].append(replace(card, tapped=False, physical_orientation="vertical"))

    replacements = {
        shield_zone_id: replace(shield, cards=tuple(c for c in shield.cards if c.instance_id not in selected)),
        hand_zone_id: replace(hand, cards=tuple(dest_cards[hand_zone_id])),
        graveyard_zone_id: replace(grave, cards=tuple(dest_cards[graveyard_zone_id])),
    }
    updated = replace(game_state,
        zones=tuple(replacements.get(z.zone_id, z) for z in game_state.zones),
        revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "シールド移動後のゲーム状態が不整合です")
    return ShieldBreakMovementResult(
        RuleDecision(DecisionStatus.LEGAL,
            "宣言後、ブレイクシールドを指定された手札・墓地へ同時移動しました。S・バック対象は509.5cにより手札から捨てたものとしてイベントを記録します。サバキZは別段階です",
            source), updated, tuple(s_back_shield_instance_ids))
