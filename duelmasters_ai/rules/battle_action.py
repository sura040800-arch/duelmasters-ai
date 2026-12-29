"""Commit verified battle losers to their rule-checked destination zones."""
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .battle_flow import BattleFlow, BattlePhase
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState, ZoneKind

SOURCE = "総合ゲームルール Ver.1.55 701.13a-e; 115.3b"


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
    """Move exactly the battle loser(s); do not infer destruction destinations."""
    from duelmasters_ai.game.state import GameState, ZoneKind

    def stop(status, reason):
        return BattleCommitResult(RuleDecision(status, reason, SOURCE), game_state)

    if flow.phase is not BattlePhase.LOSER_DESTRUCTION:
        return stop(DecisionStatus.UNKNOWN, "敗者の破壊処理段階ではありません")
    if not destruction_and_replacements_checked or not destination_authorization_checked:
        return stop(DecisionStatus.UNKNOWN, "破壊置換と各カードの移動先を確認できていません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if not flow.attacker_id or not flow.defender_id or flow.attacker_id == flow.defender_id:
        return stop(DecisionStatus.UNKNOWN, "バトル参加カードを特定できません")

    expected_losers = ({flow.attacker_id, flow.defender_id}
                       if flow.both_lost else {flow.loser_id})
    if None in expected_losers:
        return stop(DecisionStatus.UNKNOWN, "バトル敗者を特定できません")
    if set(destruction_or_leave_prevention_by_card) != expected_losers:
        return stop(DecisionStatus.UNKNOWN, "700.3の破壊・バトルゾーン離脱禁止効果の確認が敗者全員について揃っていません")
    if any(not isinstance(value, bool) for value in destruction_or_leave_prevention_by_card.values()):
        return stop(DecisionStatus.UNKNOWN, "700.3の確認結果の形式が不正です")
    actual_losers = {card_id for card_id in expected_losers
                     if not destruction_or_leave_prevention_by_card[card_id]}
    if set(loser_destination_by_card) != actual_losers:
        return stop(DecisionStatus.UNKNOWN, "700.3適用後の破壊対象だけに移動先を指定してください")

    zones = {z.zone_id: z for z in game_state.zones}
    attacker_zone = zones.get(attacker_zone_id)
    defender_zone = zones.get(defender_zone_id)
    if attacker_zone is None or defender_zone is None or attacker_zone_id == defender_zone_id:
        return stop(DecisionStatus.UNKNOWN, "攻撃側・防御側のバトルゾーンを特定できません")
    if attacker_zone.kind is not ZoneKind.BATTLE or defender_zone.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "バトル参加カードの所属先が公式バトルゾーンとして確認できません")

    participants = {}
    for zone, card_id in ((attacker_zone, flow.attacker_id),
                          (defender_zone, flow.defender_id)):
        matches = [card for card in zone.cards if card.instance_id == card_id]
        if len(matches) != 1:
            return stop(DecisionStatus.UNKNOWN, "バトル参加カードが指定ゾーンに一意に存在しません")
        participants[card_id] = (zone, matches[0])

    destinations = {}
    for card_id, destination_id in loser_destination_by_card.items():
        destination = zones.get(destination_id)
        if destination is None or destination_id in (attacker_zone_id, defender_zone_id):
            return stop(DecisionStatus.UNKNOWN, "敗者の移動先ゾーンが不正です")
        source_zone, card = participants[card_id]
        if destination.owner_id not in (None, card.owner_id):
            return stop(DecisionStatus.UNKNOWN, "敗者カードの所有者と移動先ゾーンが一致しません")
        destinations[card_id] = destination

    loser_ids = set(actual_losers)
    if not loser_ids:
        return BattleCommitResult(
            RuleDecision(DecisionStatus.LEGAL,
                         "バトル敗者は全員700.3により破壊・バトルゾーン離脱を免れるため、カードを移動しません",
                         SOURCE), game_state)
    # A simple battle mover cannot split a multi-card permanent or move an
    # Aura away from its host. Those cases require dedicated simultaneous
    # reconstruction/movement rules and must remain unresolved here.
    if any(loser_ids.intersection(composition.component_instance_ids)
           for composition in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成を含む敗者は専用の構成処理が必要です")
    if any(attachment.host_instance_id in loser_ids
           or attachment.aura_instance_id in loser_ids
           for attachment in game_state.aura_attachments):
        return stop(DecisionStatus.UNKNOWN, "オーラ装着関係を含む敗者は同時移動の専用処理が必要です")
    if any(relation.castle_instance_id in loser_ids
           or relation.shield_instance_id in loser_ids
           for relation in game_state.castle_fortifications):
        return stop(DecisionStatus.UNKNOWN, "城の要塞化関係を含む敗者は専用処理が必要です")

    # Crossgear remains in the battle zone when its host leaves. Dragheart
    # Weapons also remain temporarily; their attachment ends and a later SBA
    # pass handles the now-orphaned Weapon.
    updated_crossgear = tuple(
        relation for relation in game_state.crossgear_attachments
        if relation.crossgear_instance_id not in loser_ids
        and relation.host_instance_id not in loser_ids
    )
    updated_weapons = tuple(
        relation for relation in game_state.weapon_attachments
        if relation.host_instance_id not in loser_ids
    )

    new_zone_cards = {zone_id: list(zone.cards) for zone_id, zone in zones.items()}
    moved_cards = []
    for card_id in loser_ids:
        source_zone, card = participants[card_id]
        new_zone_cards[source_zone.zone_id].remove(card)
        destination = destinations[card_id]
        moved = replace(card, tapped=False)
        new_zone_cards[destination.zone_id].append(moved)
        moved_cards.append(card_id)

    updated_zones = tuple(
        replace(zone, cards=tuple(new_zone_cards[zone.zone_id]))
        for zone in game_state.zones
    )
    updated = replace(
        game_state,
        zones=updated_zones,
        revision=game_state.revision + 1,
        crossgear_attachments=updated_crossgear,
        weapon_attachments=updated_weapons,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "バトル敗者移動後のゲーム状態が不整合です")
    return BattleCommitResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "確認済みのバトル敗者カードを指定先へ移動しました", SOURCE),
        updated,
    )
