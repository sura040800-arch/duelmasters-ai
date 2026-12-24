"""Rule-303 Crossgear attachment actions with explicit verified prerequisites."""
from dataclasses import dataclass, replace
from typing import Literal

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import CrossgearAttachment, GameState, ZoneKind
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 303.3-303.4a"


@dataclass(frozen=True)
class CrossgearActionResult:
    decision: RuleDecision
    game_state: GameState


def cross_crossgear(
    game_state: GameState,
    *,
    card_catalog: CardCatalog,
    crossgear_instance_id: str,
    host_instance_id: str,
    battle_zone_id: str,
    action_kind: Literal["normal", "effect"],
    timing_verified: bool,
    normal_cost_payment_checked: bool = False,
    normal_cost_paid: bool = False,
    effect_authorization_checked: bool = False,
    effect_authorized: bool = False,
) -> CrossgearActionResult:
    """Attach or re-cross a Crossgear after its action-specific prerequisite is verified.

    This function does not calculate mana or interpret card text. The caller
    must provide verified payment facts for a normal cross, or verified effect
    authorization for a cross performed by an effect.
    """
    def stop(status: DecisionStatus, reason: str) -> CrossgearActionResult:
        return CrossgearActionResult(RuleDecision(status, reason, SOURCE), game_state)

    if action_kind not in ("normal", "effect"):
        return stop(DecisionStatus.UNKNOWN, "クロス方法を特定できません")
    if not timing_verified:
        return stop(DecisionStatus.UNKNOWN, "クロス可能なタイミングを確認できていません")
    if action_kind == "normal":
        if not normal_cost_payment_checked:
            return stop(DecisionStatus.UNKNOWN, "通常クロスの追加コスト支払いを確認できていません")
        if not normal_cost_paid:
            return stop(DecisionStatus.ILLEGAL, "通常クロスの追加コストが支払われていません")
    else:
        if not effect_authorization_checked:
            return stop(DecisionStatus.UNKNOWN, "効果によるクロスの指示を確認できていません")
        if not effect_authorized:
            return stop(DecisionStatus.ILLEGAL, "クロスを許可する効果がありません")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(value, str) and value.strip() for value in (
        crossgear_instance_id, host_instance_id, battle_zone_id
    )):
        return stop(DecisionStatus.UNKNOWN, "クロスギア・装着先・バトルゾーンを特定できません")
    if crossgear_instance_id == host_instance_id:
        return stop(DecisionStatus.ILLEGAL, "クロスギア自身にはクロスできません")

    battle = next((zone for zone in game_state.zones if zone.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    if battle.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "クロスには公式ゾーン種別 BATTLE の確認が必要です")
    cards = {card.instance_id: card for zone in game_state.zones for card in zone.cards}
    gear = cards.get(crossgear_instance_id)
    host = cards.get(host_instance_id)
    if gear is None or host is None:
        return stop(DecisionStatus.ILLEGAL, "クロスギアまたは装着先カードがゲーム状態に存在しません")
    battle_ids = {card.instance_id for card in battle.cards}
    if crossgear_instance_id not in battle_ids or host_instance_id not in battle_ids:
        return stop(DecisionStatus.ILLEGAL, "クロスギアと装着先はバトルゾーンに必要です")

    definitions = {}
    for definition in card_catalog.definitions:
        if definition.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[definition.card_definition_id] = definition
    gear_definition = definitions.get(gear.card_definition_id)
    host_definition = definitions.get(host.card_definition_id)
    if gear_definition is None or host_definition is None:
        return stop(DecisionStatus.UNKNOWN, "公式カード定義がカタログにありません")
    if gear_definition.validate() or host_definition.validate():
        return stop(DecisionStatus.UNKNOWN, "カード定義の検証に失敗しました")
    # This first implementation deliberately refuses multi-face definitions:
    # the state model does not yet identify the currently effective face.
    if len(gear_definition.faces) != 1 or len(host_definition.faces) != 1:
        return stop(DecisionStatus.UNKNOWN, "複数面カードの有効面を特定できません")
    if "クロスギア" not in gear_definition.faces[0].card_types:
        return stop(DecisionStatus.UNKNOWN, "クロスギアであることを公式カード定義から確認できません")
    if "クリーチャー" not in host_definition.faces[0].card_types:
        return stop(DecisionStatus.ILLEGAL, "クロス先はクリーチャーでなければなりません")

    current = next((item for item in game_state.crossgear_attachments
                    if item.crossgear_instance_id == crossgear_instance_id), None)
    if current is not None and current.host_instance_id == host_instance_id:
        return stop(DecisionStatus.ILLEGAL, "303.4a: 現在クロスしている同じクリーチャーにはクロスし直せません")

    remaining = tuple(item for item in game_state.crossgear_attachments
                      if item.crossgear_instance_id != crossgear_instance_id)
    updated = replace(
        game_state,
        crossgear_attachments=remaining + (
            CrossgearAttachment(crossgear_instance_id, host_instance_id),
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "クロス後のゲーム状態が不整合です")
    return CrossgearActionResult(
        RuleDecision(DecisionStatus.LEGAL, "公式カード定義と必要なクロス条件を確認し、クロス関係を更新しました", SOURCE),
        updated,
    )
