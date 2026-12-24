"""Rule-305 Dragheart Weapon attachment after a verified Dragheart entry."""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, WeaponAttachment, ZoneKind, ZoneState
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 305.1-305.3; 807.4b"
WEAPON_TYPES = {"ウエポン", "ドラグハート・ウエポン"}
CREATURE_TYPES = {"クリーチャー", "ドラグハート・クリーチャー"}

@dataclass(frozen=True)
class WeaponActionResult:
    decision: RuleDecision
    game_state: GameState
    events: tuple[str, ...] = ()


def attach_dragheart_weapon(game_state: GameState, *, card_catalog: CardCatalog, weapon_instance_id: str, host_instance_id: str, battle_zone_id: str, dragheart_entry_authorized: bool, host_is_creature_verified: bool) -> WeaponActionResult:
    """Record attachment only after entry and host are verified.

    This does not put a Dragheart into the battle zone, interpret the effect
    that brought it there, or resolve Dragonbreak/state-based actions.
    """
    def stop(status, reason):
        return WeaponActionResult(RuleDecision(status, reason, SOURCE), game_state)
    if not dragheart_entry_authorized:
        return stop(DecisionStatus.UNKNOWN, "ドラグハートをバトルゾーンに出す効果による出場を確認できていません")
    if not host_is_creature_verified:
        return stop(DecisionStatus.UNKNOWN, "装備先がクリーチャーであることを確認できていません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(v, str) and v.strip() for v in (weapon_instance_id, host_instance_id, battle_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "ウエポン・装備先・バトルゾーンを特定できません")
    if weapon_instance_id == host_instance_id:
        return stop(DecisionStatus.ILLEGAL, "ウエポン自身を装備先にはできません")
    battle = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    if battle.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "装備には公式ゾーン種別 BATTLE の確認が必要です")
    cards = {c.instance_id: c for z in game_state.zones for c in z.cards}
    weapon, host = cards.get(weapon_instance_id), cards.get(host_instance_id)
    if weapon is None or host is None:
        return stop(DecisionStatus.ILLEGAL, "ウエポンまたは装備先カードがゲーム状態に存在しません")
    battle_ids = {c.instance_id for c in battle.cards}
    if weapon_instance_id not in battle_ids or host_instance_id not in battle_ids:
        return stop(DecisionStatus.ILLEGAL, "ウエポンと装備先はバトルゾーンに必要です")
    definitions = {}
    for d in card_catalog.definitions:
        if d.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[d.card_definition_id] = d
    wd, hd = definitions.get(weapon.card_definition_id), definitions.get(host.card_definition_id)
    if wd is None or hd is None:
        return stop(DecisionStatus.UNKNOWN, "公式カード定義がカタログにありません")
    if wd.validate() or hd.validate():
        return stop(DecisionStatus.UNKNOWN, "カード定義の検証に失敗しました")
    def active_face(instance, definition):
        if instance.current_face_id is None:
            return definition.faces[0] if len(definition.faces) == 1 else None
        matches = [face for face in definition.faces if face.face_id == instance.current_face_id]
        return matches[0] if len(matches) == 1 else None
    weapon_face, host_face = active_face(weapon, wd), active_face(host, hd)
    if weapon_face is None or host_face is None:
        return stop(DecisionStatus.UNKNOWN, "複数面カードの現在有効面が状態から特定できません")
    if not WEAPON_TYPES.intersection(weapon_face.card_types):
        return stop(DecisionStatus.ILLEGAL, "現在有効な面はドラグハート・ウエポンではありません")
    if not CREATURE_TYPES.intersection(host_face.card_types):
        return stop(DecisionStatus.ILLEGAL, "305.2: 装備先の現在有効な面はクリーチャーではありません")
    if any(a.weapon_instance_id == weapon_instance_id for a in game_state.weapon_attachments):
        return stop(DecisionStatus.ILLEGAL, "このウエポンは既に装備先を持っています")
    updated = replace(game_state, weapon_attachments=game_state.weapon_attachments + (WeaponAttachment(weapon_instance_id, host_instance_id),), revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "装備後のゲーム状態が不整合です")
    return WeaponActionResult(RuleDecision(DecisionStatus.LEGAL, "確認済みの出場許可とカード特性に基づき装備関係を記録しました。位相は装備先と独立して保持されます", SOURCE), updated)


def detach_weapon_after_host_departure(
    game_state: GameState, *, weapon_instance_id: str, host_instance_id: str,
    battle_zone_id: str, host_departure_committed: bool,
    replacement_effects_checked: bool, host_departure_was_replaced: bool = False,
) -> WeaponActionResult:
    """Remove only the attachment link after the host has actually left.

    The Weapon remains in the battle zone temporarily. Its 703.4m state-based
    action must be processed separately; no Dragonbreak/Dragon Escape inference
    is made here.
    """
    def stop(status, reason):
        return WeaponActionResult(RuleDecision(status, reason, SOURCE), game_state)
    if not host_departure_committed or not replacement_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "装備先の離脱確定と置換効果の確認が必要です")
    if host_departure_was_replaced:
        return stop(DecisionStatus.UNKNOWN, "装備先の離脱が置換されたため、ウエポンの装備関係を変更できません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    battle = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    if battle.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "装備解除には公式ゾーン種別 BATTLE の確認が必要です")
    if any(c.instance_id == host_instance_id for c in battle.cards):
        return stop(DecisionStatus.UNKNOWN, "装備先がまだバトルゾーンに存在します")
    weapon = next((c for c in battle.cards if c.instance_id == weapon_instance_id), None)
    if weapon is None:
        return stop(DecisionStatus.UNKNOWN, "ウエポンがバトルゾーンに存在しません")
    relation = next((a for a in game_state.weapon_attachments
                     if a.weapon_instance_id == weapon_instance_id and a.host_instance_id == host_instance_id), None)
    if relation is None:
        return stop(DecisionStatus.UNKNOWN, "指定された装備関係を確認できません")
    updated = replace(game_state,
        weapon_attachments=tuple(a for a in game_state.weapon_attachments if a != relation),
        revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "装備解除後のゲーム状態が不整合です")
    return WeaponActionResult(RuleDecision(DecisionStatus.LEGAL,
        "装備先の離脱確定後、装備関係を解除しました。単独ウエポンの状況起因処理は別途必要です",
        SOURCE), updated, ("weapon_attachment_detached",))


def resolve_single_weapon_state_based_action(
    game_state: GameState, *, weapon_instance_id: str, battle_zone_id: str,
    graveyard_zone_id: str, super_dimension_zone_id: str,
    single_weapon_condition_verified: bool, graveyard_replacement_checked: bool,
    graveyard_replacement_present: bool = False,
) -> WeaponActionResult:
    """Apply 703.4m then 807.4b for a verified unattached Dragheart Weapon.

    Both zone changes are represented in the returned final state, and the
    ordered event tuple exposes the graveyard event before the mandatory return
    to the owner's Super Dimension Zone. Trigger resolution remains external.
    """
    def stop(status, reason):
        return WeaponActionResult(RuleDecision(status, reason, SOURCE), game_state)
    if not single_weapon_condition_verified or not graveyard_replacement_checked:
        return stop(DecisionStatus.UNKNOWN, "単独ウエポンの状況起因処理条件と墓地移動の置換効果確認が必要です")
    if graveyard_replacement_present:
        return stop(DecisionStatus.UNKNOWN, "墓地移動に置換効果が存在するため、専用の置換処理が必要です")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    zones = {z.zone_id: z for z in game_state.zones}
    battle, graveyard, superdim = (zones.get(battle_zone_id), zones.get(graveyard_zone_id), zones.get(super_dimension_zone_id))
    if battle is None or graveyard is None or superdim is None:
        return stop(DecisionStatus.UNKNOWN, "バトル・墓地・超次元ゾーンを特定できません")
    if battle.kind is not ZoneKind.BATTLE or graveyard.kind is not ZoneKind.GRAVEYARD or superdim.kind is not ZoneKind.SUPER_DIMENSION:
        return stop(DecisionStatus.UNKNOWN, "単独ウエポン処理には BATTLE・GRAVEYARD・SUPER_DIMENSION の公式ゾーン種別確認が必要です")
    matches = [c for c in battle.cards if c.instance_id == weapon_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "ウエポンが指定したバトルゾーンに存在しません")
    weapon = matches[0]
    if any(a.weapon_instance_id == weapon_instance_id for a in game_state.weapon_attachments):
        return stop(DecisionStatus.ILLEGAL, "装備関係が残っているため単独ウエポンではありません")
    if any(weapon_instance_id in comp.component_instance_ids for comp in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成に含まれるウエポンは専用処理が必要です")
    if superdim.owner_id != weapon.owner_id:
        return stop(DecisionStatus.UNKNOWN, "ウエポンの持ち主の超次元ゾーンを特定できません")
    if any(c.instance_id == weapon_instance_id for z in (graveyard, superdim) for c in z.cards):
        return stop(DecisionStatus.UNKNOWN, "移動先ゾーンに同じカードが既に存在します")
    new_battle = replace(battle, cards=tuple(c for c in battle.cards if c.instance_id != weapon_instance_id))
    # Rule 703.4m puts the single Weapon in the graveyard; rule 807.4b
    # immediately returns a Dragheart placed outside the battle zone.
    new_graveyard = replace(graveyard, cards=graveyard.cards + (weapon,))
    intermediate = replace(game_state, zones=tuple(
        new_battle if z.zone_id == battle_zone_id else
        new_graveyard if z.zone_id == graveyard_zone_id else z
        for z in game_state.zones), revision=game_state.revision + 1)
    returned_weapon = next(c for c in new_graveyard.cards if c.instance_id == weapon_instance_id)
    final_graveyard = replace(new_graveyard, cards=tuple(c for c in new_graveyard.cards if c.instance_id != weapon_instance_id))
    final_superdim = replace(superdim, cards=superdim.cards + (returned_weapon,))
    updated = replace(intermediate, zones=tuple(
        final_graveyard if z.zone_id == graveyard_zone_id else
        final_superdim if z.zone_id == super_dimension_zone_id else z
        for z in intermediate.zones), revision=intermediate.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "超次元ゾーンへの帰還後のゲーム状態が不整合です")
    return WeaponActionResult(RuleDecision(DecisionStatus.LEGAL,
        "703.4mで墓地に置いた後、807.4bにより持ち主の超次元ゾーンへ戻しました。誘発効果の解決は別処理です",
        SOURCE), updated, ("weapon_put_into_graveyard", "dragheart_returned_to_super_dimension"))
