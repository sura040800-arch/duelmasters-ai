"""Rule-306 Dragheart Fortress deployment with explicit face verification."""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, ZoneKind
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 306.1-306.3; 807.4"
FORTRESS_TYPES = {"フォートレス", "ドラグハート・フォートレス"}

@dataclass(frozen=True)
class FortressActionResult:
    decision: RuleDecision
    game_state: GameState


def deploy_dragheart_fortress(game_state: GameState, *, card_catalog: CardCatalog, fortress_instance_id: str, super_dimension_zone_id: str, battle_zone_id: str, dragheart_entry_authorized: bool, fortress_face_verified: bool) -> FortressActionResult:
    """Move a verified Dragheart Fortress face from Super Dimension to battle.

    A Fortress can remain alone in the battle zone. Its upright/untapped
    position is sideways, represented independently from the tapped flag.
    This does not interpret the effect that authorizes Dragheart deployment.
    """
    def stop(status, reason):
        return FortressActionResult(RuleDecision(status, reason, SOURCE), game_state)
    if not dragheart_entry_authorized or not fortress_face_verified:
        return stop(DecisionStatus.UNKNOWN, "ドラグハート出場許可とフォートレス面を確認できていません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(v, str) and v.strip() for v in (fortress_instance_id, super_dimension_zone_id, battle_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "フォートレスまたはゾーンを特定できません")
    if super_dimension_zone_id == battle_zone_id:
        return stop(DecisionStatus.UNKNOWN, "移動元とバトルゾーンが同一です")
    zones = {z.zone_id: z for z in game_state.zones}
    source, battle = zones.get(super_dimension_zone_id), zones.get(battle_zone_id)
    if source is None or battle is None:
        return stop(DecisionStatus.UNKNOWN, "超次元ゾーンまたはバトルゾーンを特定できません")
    if source.kind is not ZoneKind.SUPER_DIMENSION or battle.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "ドラグハート配置には公式ゾーン種別 SUPER_DIMENSION から BATTLE への移動確認が必要です")
    matches = [c for c in source.cards if c.instance_id == fortress_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "フォートレスが持ち主の超次元ゾーンに存在しません")
    card = matches[0]
    if source.owner_id != card.owner_id:
        return stop(DecisionStatus.UNKNOWN, "フォートレスの持ち主の超次元ゾーンではありません")
    if any(c.instance_id == fortress_instance_id for c in battle.cards):
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンに同じ物理カードが既に存在します")
    definitions = {}
    for d in card_catalog.definitions:
        if d.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[d.card_definition_id] = d
    definition = definitions.get(card.card_definition_id)
    if definition is None or definition.validate():
        return stop(DecisionStatus.UNKNOWN, "有効な公式カード定義がありません")
    if card.current_face_id is None:
        if len(definition.faces) != 1:
            return stop(DecisionStatus.UNKNOWN, "複数面ドラグハートの現在面が状態に記録されていません")
        active_face = definition.faces[0]
    else:
        active_faces = [face for face in definition.faces if face.face_id == card.current_face_id]
        if len(active_faces) != 1:
            return stop(DecisionStatus.UNKNOWN, "current_face_id が公式カード定義の面と一致しません")
        active_face = active_faces[0]
    if not FORTRESS_TYPES.intersection(active_face.card_types):
        return stop(DecisionStatus.ILLEGAL, "現在有効な面はフォートレスではありません")
    if any(fortress_instance_id in comp.component_instance_ids for comp in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "複数カード構成に含まれるため専用処理が必要です")
    moved = replace(card, tapped=False, physical_orientation="horizontal")
    new_source = replace(source, cards=tuple(c for c in source.cards if c.instance_id != fortress_instance_id))
    new_battle = replace(battle, cards=battle.cards + (moved,))
    updated = replace(game_state, zones=tuple(new_source if z.zone_id == super_dimension_zone_id else new_battle if z.zone_id == battle_zone_id else z for z in game_state.zones), revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "配置後のゲーム状態が不整合です")
    return FortressActionResult(RuleDecision(DecisionStatus.LEGAL, "フォートレスをバトルゾーンに配置し、306.3に従って横向き正位置で記録しました", SOURCE), updated)
