"""Batch state-based processing for multiple orphaned Dragheart Weapons.

Official basis: Ver.1.55 rules 703.3, 703.4m and 807.4b.
All currently applicable state-based actions are processed as one event.
"""
from dataclasses import dataclass, replace

from duelmasters_ai.game.state import GameState
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 703.3-703.4m; 807.4b"


@dataclass(frozen=True)
class WeaponBatchSBAResult:
    decision: RuleDecision
    game_state: GameState
    events: tuple[str, ...] = ()


def resolve_orphaned_weapons_batch(
    game_state: GameState, *,
    weapon_instance_ids: tuple[str, ...],
    battle_zone_id: str,
    graveyard_zone_ids_by_owner: dict[str, str],
    super_dimension_zone_ids_by_owner: dict[str, str],
    all_single_weapon_conditions_verified: bool,
    all_graveyard_replacements_checked: bool,
    any_graveyard_replacement_present: bool = False,
) -> WeaponBatchSBAResult:
    """Resolve all listed single Weapons in one SBA batch.

    The caller must identify the complete set of Weapons affected by the
    current SBA check and verify replacement effects for every graveyard move.
    No trigger processing or replacement-effect execution is performed here.
    """
    def stop(status, reason):
        return WeaponBatchSBAResult(RuleDecision(status, reason, SOURCE), game_state)

    flags = (
        all_single_weapon_conditions_verified,
        all_graveyard_replacements_checked,
        any_graveyard_replacement_present,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "状況起因処理・置換効果の確認フラグが不正です")
    if not isinstance(game_state, GameState):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    if not isinstance(battle_zone_id, str) or not battle_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンIDが不正です")
    for mapping in (graveyard_zone_ids_by_owner, super_dimension_zone_ids_by_owner):
        if (not isinstance(mapping, dict)
                or any(not isinstance(owner, str) or not owner.strip()
                       or not isinstance(zone_id, str) or not zone_id.strip()
                       for owner, zone_id in mapping.items())):
            return stop(DecisionStatus.UNKNOWN, "所有者別の移動先ゾーン対応表が不正です")
    if not all_single_weapon_conditions_verified or not all_graveyard_replacements_checked:
        return stop(DecisionStatus.UNKNOWN, "対象全ウエポンの単独状態と墓地移動の置換効果確認が必要です")
    if any_graveyard_replacement_present:
        return stop(DecisionStatus.UNKNOWN, "墓地移動の置換効果が存在するため、置換処理を先に完了してください")
    if not isinstance(weapon_instance_ids, tuple) or not weapon_instance_ids:
        return stop(DecisionStatus.UNKNOWN, "同時処理するウエポン群を特定できません")
    if any(not isinstance(x, str) or not x.strip() for x in weapon_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "ウエポンIDが不正です")
    if len(set(weapon_instance_ids)) != len(weapon_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "ウエポンIDが重複しています")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")

    zones = {z.zone_id: z for z in game_state.zones}
    battle = zones.get(battle_zone_id)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    cards = {c.instance_id: c for c in battle.cards}
    if any(x not in cards for x in weapon_instance_ids):
        return stop(DecisionStatus.ILLEGAL, "指定されたウエポンの一部がバトルゾーンにありません")
    if any(any(a.weapon_instance_id == x for a in game_state.weapon_attachments)
           for x in weapon_instance_ids):
        return stop(DecisionStatus.ILLEGAL, "装備関係が残るウエポンは単独ウエポンではありません")
    if any(any(x in comp.component_instance_ids for comp in game_state.compositions)
           for x in weapon_instance_ids):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成に含まれるウエポンは専用処理が必要です")

    owner_destinations = {}
    for instance_id in weapon_instance_ids:
        owner_id = cards[instance_id].owner_id
        grave_id = graveyard_zone_ids_by_owner.get(owner_id)
        super_id = super_dimension_zone_ids_by_owner.get(owner_id)
        grave, superdim = zones.get(grave_id), zones.get(super_id)
        if (grave is None or superdim is None
                or grave_id == super_id
                or grave_id == battle_zone_id
                or super_id == battle_zone_id):
            return stop(DecisionStatus.UNKNOWN, f"{owner_id}の墓地または超次元ゾーンを特定できません")
        # A graveyard is player-owned; an ownerless/shared zone is not accepted.
        if grave.owner_id != owner_id or superdim.owner_id != owner_id:
            return stop(DecisionStatus.UNKNOWN, f"{owner_id}の移動先ゾーンの所有者が一致しません")
        owner_destinations[owner_id] = (grave_id, super_id)

    selected = set(weapon_instance_ids)
    for instance_id in selected:
        for zone in game_state.zones:
            if zone.zone_id != battle_zone_id and any(c.instance_id == instance_id for c in zone.cards):
                return stop(DecisionStatus.UNKNOWN, "同じウエポンが複数ゾーンに存在します")

    # 703.3: apply every currently applicable SBA in this batch as one event.
    # Represent the intermediate 703.4m graveyard placements together, then
    # immediately apply 807.4b to return each Dragheart to its owner's zone.
    intermediate_zones = []
    for zone in game_state.zones:
        if zone.zone_id == battle_zone_id:
            intermediate_zones.append(replace(zone, cards=tuple(
                c for c in zone.cards if c.instance_id not in selected)))
        else:
            additions = tuple(cards[x] for x in weapon_instance_ids
                              if owner_destinations[cards[x].owner_id][0] == zone.zone_id)
            intermediate_zones.append(replace(zone, cards=zone.cards + additions) if additions else zone)
    intermediate = replace(game_state, zones=tuple(intermediate_zones), revision=game_state.revision + 1)

    final_zones = []
    for zone in intermediate.zones:
        returning = tuple(c for c in zone.cards
                          if c.instance_id in selected
                          and owner_destinations[c.owner_id][0] == zone.zone_id)
        if returning:
            final_zones.append(replace(zone, cards=tuple(c for c in zone.cards if c not in returning)))
        else:
            final_zones.append(zone)
    for owner_id, (_, super_id) in owner_destinations.items():
        additions = tuple(cards[x] for x in weapon_instance_ids if cards[x].owner_id == owner_id)
        final_zones = [replace(z, cards=z.cards + additions) if z.zone_id == super_id else z
                       for z in final_zones]
    updated = replace(intermediate, zones=tuple(final_zones), revision=intermediate.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "同時処理後のゲーム状態が不整合です")
    events = tuple(event for _ in weapon_instance_ids
                   for event in ("weapon_put_into_graveyard", "dragheart_returned_to_super_dimension"))
    return WeaponBatchSBAResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "703.3に従い対象ウエポンの状況起因処理を同時イベントとして処理し、各カードを703.4mの墓地移動後、807.4bで持ち主の超次元ゾーンへ戻しました。誘発効果は別処理です",
                     SOURCE),
        updated, events)
