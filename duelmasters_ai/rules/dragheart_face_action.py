"""Explicit Dragonbreak face transformation (Comprehensive Rules 807.1a).

This is deliberately separate from Dragon Escape, which is a replacement effect.
"""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, ZoneKind
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 807.1a-807.3"
WEAPON_TYPES = {"ウエポン", "ドラグハート・ウエポン"}
FORTRESS_TYPES = {"フォートレス", "ドラグハート・フォートレス"}
CREATURE_TYPES = {"クリーチャー", "ドラグハート・クリーチャー"}


@dataclass(frozen=True)
class DragheartFaceResult:
    decision: RuleDecision
    game_state: GameState
    events: tuple[str, ...] = ()


def transform_dragheart_by_dragonbreak(
    game_state: GameState, *, card_catalog: CardCatalog,
    card_instance_id: str, battle_zone_id: str, target_face_id: str,
    dragonbreak_resolution_verified: bool,
) -> DragheartFaceResult:
    """Apply an already-verified Dragonbreak from Weapon/Fortress to Creature.

    The card's tapped state and physical orientation are preserved, as required
    by 807.1a. If the transforming card was an attached Weapon, its attachment
    relationship is removed because that physical card is now a Creature.
    The card-specific condition/effect that causes Dragonbreak is not evaluated.
    """
    def stop(status, reason):
        return DragheartFaceResult(RuleDecision(status, reason, SOURCE), game_state)

    if not dragonbreak_resolution_verified:
        return stop(DecisionStatus.UNKNOWN, "龍解能力の条件達成と解決を確認できていません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(v, str) and v.strip() for v in
               (card_instance_id, battle_zone_id, target_face_id)):
        return stop(DecisionStatus.UNKNOWN, "カード・バトルゾーン・変化先の面を特定できません")
    battle = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    if battle.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンが公式のバトルゾーンであると確認できません")
    matches = [c for c in battle.cards if c.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "対象ドラグハートが指定したバトルゾーンに存在しません")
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
            return stop(DecisionStatus.UNKNOWN, "複数面ドラグハートの現在面が状態に記録されていません")
        source_face = definition.faces[0]
    else:
        source_matches = [f for f in definition.faces if f.face_id == card.current_face_id]
        if len(source_matches) != 1:
            return stop(DecisionStatus.UNKNOWN, "現在面IDが公式カード定義と一致しません")
        source_face = source_matches[0]
    target_matches = [f for f in definition.faces if f.face_id == target_face_id]
    if len(target_matches) != 1:
        return stop(DecisionStatus.UNKNOWN, "龍解先の面IDが公式カード定義と一致しません")
    target_face = target_matches[0]
    source_types = set(source_face.card_types)
    target_types = set(target_face.card_types)
    if not (source_types.intersection(WEAPON_TYPES | FORTRESS_TYPES)):
        return stop(DecisionStatus.ILLEGAL, "現在面はドラグハート・ウエポン/フォートレスではありません")
    if not target_types.intersection(CREATURE_TYPES):
        return stop(DecisionStatus.ILLEGAL, "龍解先の面がクリーチャーではありません")
    if source_face.face_id == target_face.face_id:
        return stop(DecisionStatus.ILLEGAL, "変化前と変化先の面が同一です")

    attached = tuple(a for a in game_state.weapon_attachments
                     if a.weapon_instance_id == card_instance_id)
    if attached and not source_types.intersection(WEAPON_TYPES):
        return stop(DecisionStatus.UNKNOWN, "ウエポン以外の面に装備関係が残っており、状態を確定できません")
    # Phase is unchanged (807.1a); physical orientation follows the new Creature face.
    creature_orientation = "horizontal" if card.tapped else "vertical"
    updated_card = replace(card, current_face_id=target_face.face_id,
                           physical_orientation=creature_orientation)
    updated_battle = replace(battle, cards=tuple(
        updated_card if c.instance_id == card_instance_id else c for c in battle.cards))
    updated = replace(
        game_state,
        zones=tuple(updated_battle if z.zone_id == battle_zone_id else z
                    for z in game_state.zones),
        weapon_attachments=tuple(a for a in game_state.weapon_attachments
                                  if a.weapon_instance_id != card_instance_id),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "龍解後のゲーム状態が不整合です")
    events = ("dragheart_face_changed",)
    if attached:
        events += ("weapon_attachment_detached_on_dragonbreak",)
    return DragheartFaceResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "807.1aに従いクリーチャー面へ龍解しました。位相は変化させていません",
                     SOURCE),
        updated, events,
    )
