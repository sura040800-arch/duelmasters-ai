"""Dragon Escape (807.1b) as a verified replacement of a would-leave event.

This is separate from Dragonbreak (807.1a). It does not move the physical card
out of the battle zone and never applies a second replacement to the same event.
"""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, WeaponAttachment
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 101.5; 807.1b-807.3"
CREATURE_TYPES = {"クリーチャー", "ドラグハート・クリーチャー"}
WEAPON_TYPES = {"ウエポン", "ドラグハート・ウエポン"}
FORTRESS_TYPES = {"フォートレス", "ドラグハート・フォートレス"}


@dataclass(frozen=True)
class DragonEscapeResult:
    decision: RuleDecision
    game_state: GameState
    events: tuple[str, ...] = ()


def apply_dragon_escape_replacement(
    game_state: GameState, *, card_catalog: CardCatalog,
    card_instance_id: str, battle_zone_id: str, target_face_id: str,
    dragon_escape_ability_id: str,
    would_leave_event_verified: bool,
    dragon_escape_condition_verified: bool,
    selected_in_replacement_window: bool,
    event_already_replaced: bool,
    weapon_host_instance_id: str | None = None,
    weapon_host_verified: bool = False,
) -> DragonEscapeResult:
    """Replace a verified would-leave event with a flip to a cheaper face.

    The caller must establish the card-specific Dragon Escape condition and
    resolve replacement-effect ordering (101.5) before calling this function.
    The action itself validates the printed Dragon Escape ability, current and
    target faces, and strict cost reduction. The physical card remains in battle.

    If the new face is a Weapon, a verified Creature host must be supplied.
    If the new face is a Fortress, any Weapons attached to this card as a
    Creature are detached and left in battle for their own 703.4m/807.4b SBA.
    This function does not resolve that subsequent SBA or triggers.
    """
    def stop(status, reason):
        return DragonEscapeResult(RuleDecision(status, reason, SOURCE), game_state)

    if event_already_replaced:
        return stop(DecisionStatus.UNKNOWN,
                    "同一イベントには置換効果を重ねて適用できません（101.5）")
    if not would_leave_event_verified:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを離れるイベントが確定していません")
    if not dragon_escape_condition_verified:
        return stop(DecisionStatus.UNKNOWN, "カード固有の龍回避条件を確認できていません")
    if not selected_in_replacement_window:
        return stop(DecisionStatus.UNKNOWN,
                    "101.5の置換効果選択で龍回避が選ばれたことを確認できていません")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(v, str) and v.strip() for v in
               (card_instance_id, battle_zone_id, target_face_id, dragon_escape_ability_id)):
        return stop(DecisionStatus.UNKNOWN, "カード・ゾーン・変化先・能力IDを特定できません")
    battle = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    matches = [c for c in battle.cards if c.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "龍回避するカードが指定したバトルゾーンにありません")
    card = matches[0]

    definitions = {}
    for definition in card_catalog.definitions:
        if definition.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[definition.card_definition_id] = definition
    definition = definitions.get(card.card_definition_id)
    if definition is None or definition.validate():
        return stop(DecisionStatus.UNKNOWN, "有効な公式カード定義がありません")

    if card.current_face_id is None:
        if len(definition.faces) != 1:
            return stop(DecisionStatus.UNKNOWN, "複数面カードの現在有効面が記録されていません")
        source_face = definition.faces[0]
    else:
        current = [f for f in definition.faces if f.face_id == card.current_face_id]
        if len(current) != 1:
            return stop(DecisionStatus.UNKNOWN, "現在面IDが公式カード定義と一致しません")
        source_face = current[0]
    if not set(source_face.card_types).intersection(CREATURE_TYPES):
        return stop(DecisionStatus.ILLEGAL, "龍回避の適用時点で有効な面がクリーチャーではありません")

    abilities = [a for a in definition.abilities
                 if a.ability_id == dragon_escape_ability_id
                 and a.source_face_id == source_face.face_id]
    if len(abilities) != 1:
        return stop(DecisionStatus.UNKNOWN, "指定された龍回避能力が現在のクリーチャー面にありません")
    if "龍回避" not in abilities[0].printed_text:
        return stop(DecisionStatus.UNKNOWN, "能力テキストから龍回避を確認できません")

    targets = [f for f in definition.faces if f.face_id == target_face_id]
    if len(targets) != 1:
        return stop(DecisionStatus.UNKNOWN, "変化先の面IDが公式カード定義と一致しません")
    target_face = targets[0]
    if source_face.cost is None or target_face.cost is None:
        return stop(DecisionStatus.UNKNOWN, "変化前後のコスト情報が不足しています")
    if target_face.cost >= source_face.cost:
        return stop(DecisionStatus.ILLEGAL, "龍回避先は現在面よりコストの小さい面でなければなりません")

    target_types = set(target_face.card_types)
    target_is_weapon = bool(target_types.intersection(WEAPON_TYPES))
    target_is_fortress = bool(target_types.intersection(FORTRESS_TYPES))
    if target_is_weapon == target_is_fortress:
        return stop(DecisionStatus.UNKNOWN,
                    "変化先がウエポン面かフォートレス面か一意に判定できません")

    existing_as_weapon = [a for a in game_state.weapon_attachments
                          if a.weapon_instance_id == card_instance_id]
    if existing_as_weapon:
        return stop(DecisionStatus.UNKNOWN, "クリーチャー面のカードにウエポン装備元関係が残っています")

    new_attachments = list(game_state.weapon_attachments)
    orphaned_weapons = [a for a in new_attachments if a.host_instance_id == card_instance_id]
    new_attachments = [a for a in new_attachments if a.host_instance_id != card_instance_id]

    if target_is_weapon:
        if not weapon_host_verified or not isinstance(weapon_host_instance_id, str) or not weapon_host_instance_id.strip():
            return stop(DecisionStatus.UNKNOWN, "ウエポン面の装備先クリーチャーが確認できていません")
        if weapon_host_instance_id == card_instance_id:
            return stop(DecisionStatus.ILLEGAL, "ウエポン自身を装備先にはできません")
        host = next((c for c in battle.cards if c.instance_id == weapon_host_instance_id), None)
        if host is None:
            return stop(DecisionStatus.UNKNOWN, "指定された装備先がバトルゾーンにありません")
        host_definition = definitions.get(host.card_definition_id)
        if host_definition is None or host_definition.validate():
            return stop(DecisionStatus.UNKNOWN, "装備先の公式カード定義がありません")
        if host.current_face_id is None:
            if len(host_definition.faces) != 1:
                return stop(DecisionStatus.UNKNOWN, "装備先の現在有効面が特定できません")
            host_face = host_definition.faces[0]
        else:
            host_faces = [f for f in host_definition.faces if f.face_id == host.current_face_id]
            if len(host_faces) != 1:
                return stop(DecisionStatus.UNKNOWN, "装備先の現在面IDが不正です")
            host_face = host_faces[0]
        if not set(host_face.card_types).intersection(CREATURE_TYPES):
            return stop(DecisionStatus.ILLEGAL, "ウエポンの装備先が現在クリーチャーではありません")
        if any(a.weapon_instance_id == card_instance_id for a in new_attachments):
            return stop(DecisionStatus.UNKNOWN, "同じカードに既存のウエポン装備関係があります")
        new_attachments.append(WeaponAttachment(card_instance_id, weapon_host_instance_id))

    if target_is_weapon:
        # Weapons are always in their untapped phase independently of the host.
        updated_card = replace(card, current_face_id=target_face.face_id,
                               tapped=False, physical_orientation="horizontal")
    else:
        # Fortress upright/untapped orientation is horizontal (306.3).
        orientation = "vertical" if card.tapped else "horizontal"
        updated_card = replace(card, current_face_id=target_face.face_id,
                               physical_orientation=orientation)

    updated_battle = replace(battle, cards=tuple(
        updated_card if c.instance_id == card_instance_id else c for c in battle.cards))
    updated = replace(
        game_state,
        zones=tuple(updated_battle if z.zone_id == battle_zone_id else z
                    for z in game_state.zones),
        weapon_attachments=tuple(new_attachments),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "龍回避後のゲーム状態が不整合です")

    events = ["dragon_escape_replaced_would_leave_event", "dragheart_face_changed"]
    if orphaned_weapons:
        events.append("attached_weapons_detached_pending_state_based_action")
    if target_is_weapon:
        events.append("dragheart_weapon_attached_to_verified_creature")
    return DragonEscapeResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "807.1bの龍回避で離脱イベントを置換し、より低コストの面へ裏返しました",
                     SOURCE),
        updated, tuple(events),
    )
