"""Verified batch action for the 703.4c zero-power creature SBA.

Only plain, single-card creatures without Aura/composition relationships are
handled here. Card-specific type, current power, and replacement checks are
external verified facts; unknown cases stop without mutation.
"""
from dataclasses import dataclass, replace

from duelmasters_ai.game.state import GameState
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 703.4c; 703.3"


@dataclass(frozen=True)
class PowerZeroCreatureBatchResult:
    decision: RuleDecision
    game_state: GameState
    destroyed_instance_ids: tuple[str, ...] = ()


def resolve_power_zero_creatures_batch(
    game_state: GameState,
    *,
    creature_instance_ids: tuple[str, ...],
    battle_zone_id: str,
    graveyard_zone_ids_by_owner: dict[str, str],
    current_power_by_card: dict[str, int],
    creature_type_verified_ids: tuple[str, ...],
    all_power_values_verified: bool,
    all_creature_types_verified: bool,
    all_destruction_replacements_checked: bool,
    destruction_or_leave_prevention_by_card: dict[str, bool],
    any_destruction_replacement_present: bool = False,
) -> PowerZeroCreatureBatchResult:
    """Destroy all verified <=0-power creatures together, only without replacements."""
    def stop(status, reason):
        return PowerZeroCreatureBatchResult(
            RuleDecision(status, reason, SOURCE), game_state)

    if not creature_instance_ids or len(set(creature_instance_ids)) != len(creature_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "対象クリーチャーIDが空、または重複しています")
    if (not all_power_values_verified or not all_creature_types_verified
            or not all_destruction_replacements_checked):
        return stop(DecisionStatus.UNKNOWN, "現在パワー・クリーチャー種別・破壊置換効果の確認が完了していません")
    if set(destruction_or_leave_prevention_by_card) != set(creature_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "700.3の破壊・バトルゾーン離脱禁止効果の確認が対象全てについて揃っていません")
    if any(not isinstance(value, bool) for value in destruction_or_leave_prevention_by_card.values()):
        return stop(DecisionStatus.UNKNOWN, "700.3の確認結果の形式が不正です")
    if set(creature_type_verified_ids) != set(creature_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "対象全てのクリーチャー種別確認が揃っていません")
    if set(current_power_by_card) != set(creature_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "対象全ての現在パワー情報が揃っていません")
    if any(isinstance(power, bool) or not isinstance(power, int) for power in current_power_by_card.values()):
        return stop(DecisionStatus.UNKNOWN, "現在パワー情報の形式が不正です")
    if any(power > 0 for power in current_power_by_card.values()):
        return stop(DecisionStatus.ILLEGAL, "パワーが0以下ではないクリーチャーが含まれています")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")

    zones = {z.zone_id: z for z in game_state.zones}
    battle = zones.get(battle_zone_id)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    cards = {c.instance_id: c for c in battle.cards}
    if any(card_id not in cards for card_id in creature_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "対象カードがバトルゾーンに存在しません")
    # 700.3: a creature that cannot be destroyed OR cannot leave the battle
    # zone ignores the <=0-power SBA. Such cards are not part of this batch.
    eligible_ids = tuple(
        card_id for card_id in creature_instance_ids
        if not destruction_or_leave_prevention_by_card[card_id]
    )
    if not eligible_ids:
        return PowerZeroCreatureBatchResult(
            RuleDecision(DecisionStatus.LEGAL,
                         "対象は全て700.3によりパワー0以下の状況起因処理を無視するため、状態を変更しません",
                         SOURCE), game_state)
    if any_destruction_replacement_present:
        return stop(DecisionStatus.UNKNOWN, "破壊置換効果があるため専用の置換処理が必要です")
    selected = set(eligible_ids)

    # Composition/Aura cards need dedicated simultaneous reconstruction or
    # attachment movement. Do not silently split them with this simple action.
    if any(selected.intersection(comp.component_instance_ids)
           for comp in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成の一部は専用の再構築処理が必要です")
    if any(aura.host_instance_id in selected or aura.aura_instance_id in selected
           for aura in game_state.aura_attachments):
        return stop(DecisionStatus.UNKNOWN, "オーラ装着関係は同時移動の専用処理が必要です")
    if any(item.castle_instance_id in selected or item.shield_instance_id in selected
           for item in game_state.castle_fortifications):
        return stop(DecisionStatus.UNKNOWN, "城の要塞化関係を含む状態は専用処理が必要です")
    if any(item.weapon_instance_id in selected
           for item in game_state.weapon_attachments):
        return stop(DecisionStatus.UNKNOWN, "対象がウエポン装備関係のウエポンです")

    destinations = {}
    for card_id in eligible_ids:
        owner_id = cards[card_id].owner_id
        grave_id = graveyard_zone_ids_by_owner.get(owner_id)
        grave = zones.get(grave_id)
        if grave is None or grave_id == battle_zone_id:
            return stop(DecisionStatus.UNKNOWN, f"{owner_id}の墓地を特定できません")
        if grave.owner_id not in (None, owner_id):
            return stop(DecisionStatus.UNKNOWN, f"{owner_id}の墓地所有者が一致しません")
        if any(c.instance_id == card_id for c in grave.cards):
            return stop(DecisionStatus.UNKNOWN, "移動先の墓地に同じカードが既に存在します")
        destinations[card_id] = grave_id

    # One 703.3 event: all qualifying creatures leave together.
    additions = {zone_id: [] for zone_id in zones}
    for card_id in eligible_ids:
        additions[destinations[card_id]].append(cards[card_id])
    updated_zones = []
    for zone in game_state.zones:
        if zone.zone_id == battle_zone_id:
            updated_zones.append(replace(
                zone, cards=tuple(c for c in zone.cards if c.instance_id not in selected)))
        elif additions[zone.zone_id]:
            updated_zones.append(replace(zone, cards=zone.cards + tuple(additions[zone.zone_id])))
        else:
            updated_zones.append(zone)

    # Crossgear remains in the battle zone when its host leaves; only detach
    # the relation. A now-unattached Dragheart Weapon is handled by a later SBA pass.
    updated_crossgear = tuple(
        relation for relation in game_state.crossgear_attachments
        if relation.crossgear_instance_id not in selected
        and relation.host_instance_id not in selected
    )
    updated_weapons = tuple(
        relation for relation in game_state.weapon_attachments
        if relation.host_instance_id not in selected
    )
    updated = replace(
        game_state,
        zones=tuple(updated_zones),
        crossgear_attachments=updated_crossgear,
        weapon_attachments=updated_weapons,
        revision=game_state.revision + 1,
    )
    errors = updated.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "同時破壊後の状態が不整合です: " + "; ".join(errors))
    return PowerZeroCreatureBatchResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "パワー0以下の対象クリーチャーを703.3に従い同時に破壊しました。誘発型能力と後続SBAは別途処理します",
                     SOURCE),
        updated, eligible_ids)
