"""Zone-dependent characteristics for Tamaseed/Creatures (official Q&A 49937).

Outside the battle zone, the card has both printed types. In the battle zone,
it is always a Tamaseed and is a Creature only while its verified condition is
met. The example evaluator for 《漆黒の深淵 ジャシン帝》 counts its controller's
Darkness creatures and Darkness Tamaseeds on the battle zone.
"""
from dataclasses import dataclass

from .static_continuous_effects import (
    AbilityModifier,
    ElementCharacteristics,
    PowerModifier,
    StaticCharacteristicProjection,
    StaticContinuousEffect,
    project_static_characteristics,
)
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision

TAMASEED = "タマシード"
CREATURE = "クリーチャー"
DARKNESS = "闇"
SOURCE = "公式Q&A 49937: https://dm.takaratomy.co.jp/rule/qa/49937/"


@dataclass(frozen=True)
class BoardElementSnapshot:
    instance_id: str
    controller_id: str
    zone_id: str
    civilizations: frozenset[str]
    card_types: frozenset[str]
    characteristics_verified: bool


@dataclass(frozen=True)
class JashinTeioConditionResult:
    source_instance_id: str
    qualifying_element_ids: tuple[str, ...]
    creature_condition_met: bool


def evaluate_jashin_teio_creature_condition(
    *,
    source_instance_id: str,
    controller_id: str,
    battle_zone_id: str,
    board_elements: tuple[BoardElementSnapshot, ...],
) -> tuple[JashinTeioConditionResult | None, RuleDecision]:
    """Evaluate the Q&A 49937 《漆黒の深淵 ジャシン帝》 example condition.

    Counts each qualifying physical element once when it is controlled by the
    card's controller, is in the battle zone, has Darkness civilization, and
    is either a Creature or a Tamaseed. A Tamaseed/Creature with both types is
    still one element, not two. All supplied board characteristics must be
    verified; incomplete snapshots return UNKNOWN.
    """
    if any(not isinstance(value, str) or not value.strip()
           for value in (source_instance_id, controller_id, battle_zone_id)):
        return None, _unknown("対象カード・プレイヤー・バトルゾーンを特定できません")
    if not isinstance(board_elements, tuple):
        return None, _unknown("バトルゾーンの特性一覧が不正です")

    ids: list[str] = []
    for element in board_elements:
        if not isinstance(element, BoardElementSnapshot):
            return None, _unknown("盤面要素の形式が不正です")
        if (
            not isinstance(element.instance_id, str) or not element.instance_id.strip()
            or not isinstance(element.controller_id, str) or not element.controller_id.strip()
            or not isinstance(element.zone_id, str) or not element.zone_id.strip()
            or not isinstance(element.civilizations, frozenset)
            or any(not isinstance(value, str) or not value.strip() for value in element.civilizations)
            or not isinstance(element.card_types, frozenset)
            or any(not isinstance(value, str) or not value.strip() for value in element.card_types)
            or type(element.characteristics_verified) is not bool
        ):
            return None, _unknown("盤面要素の特性情報が不足または不正です")
        if not element.characteristics_verified:
            return None, _unknown("未確認の盤面要素があるため条件を確定できません")
        ids.append(element.instance_id)
    if len(ids) != len(set(ids)):
        return None, _unknown("盤面要素のカード個体IDが重複しています")

    source_matches = [
        item for item in board_elements
        if item.instance_id == source_instance_id
    ]
    if len(source_matches) != 1:
        return None, _unknown("対象の《漆黒の深淵 ジャシン帝》が盤面一覧にありません")
    source = source_matches[0]
    if (
        source.controller_id != controller_id
        or source.zone_id != battle_zone_id
        or DARKNESS not in source.civilizations
        or not {TAMASEED, CREATURE}.issubset(source.card_types)
    ):
        return None, _unknown("対象カードが公式Q&Aの例示条件に一致しません")

    qualifying = tuple(sorted(
        item.instance_id
        for item in board_elements
        if item.controller_id == controller_id
        and item.zone_id == battle_zone_id
        and DARKNESS in item.civilizations
        and bool(item.card_types & {TAMASEED, CREATURE})
    ))
    met = len(qualifying) >= 4
    result = JashinTeioConditionResult(
        source_instance_id=source_instance_id,
        qualifying_element_ids=qualifying,
        creature_condition_met=met,
    )
    reason = (
        "自分の闇のクリーチャーと闇のタマシードが合計4つ以上あるため、クリーチャーとして扱います"
        if met
        else "自分の闇のクリーチャーと闇のタマシードが合計4つ未満のため、タマシードとしてのみ扱います"
    )
    return result, _legal(reason)


def project_tamaseed_creature_characteristics(
    *,
    instance_id: str,
    zone_id: str,
    battle_zone_id: str,
    civilizations: frozenset[str],
    printed_card_types: frozenset[str],
    creature_condition_met: bool | None = None,
    condition_verified: bool = False,
) -> tuple[ElementCharacteristics | None, RuleDecision]:
    """Project a Tamaseed/Creature's effective types in its current zone.

    Outside the battle zone, both types always apply. In the battle zone,
    Tamaseed always applies and Creature applies only when the supplied
    card-specific condition is verified as met. This function does not infer
    the condition; use the dedicated Jashin Teio evaluator for its Q&A example.
    """
    if any(not isinstance(value, str) or not value.strip()
           for value in (instance_id, zone_id, battle_zone_id)):
        return None, _unknown("カード個体またはゾーンを特定できません")
    if (
        not isinstance(civilizations, frozenset)
        or any(not isinstance(value, str) or not value.strip() for value in civilizations)
        or not isinstance(printed_card_types, frozenset)
        or any(not isinstance(value, str) or not value.strip() for value in printed_card_types)
    ):
        return None, _unknown("印刷された文明・カードタイプが不正です")
    if not {TAMASEED, CREATURE}.issubset(printed_card_types):
        return None, _unknown("タマシード/クリーチャーの印刷情報を確認できません")

    if zone_id != battle_zone_id:
        effective_types = printed_card_types
    else:
        if type(condition_verified) is not bool or type(creature_condition_met) is not bool:
            return None, _unknown("バトルゾーンでのクリーチャー化条件の確認値が不正です")
        if not condition_verified:
            return None, _unknown("バトルゾーンでのクリーチャー化条件が未確認です")
        effective_types = (
            printed_card_types
            if creature_condition_met
            else frozenset(value for value in printed_card_types if value != CREATURE)
        )
    return (
        ElementCharacteristics(
            instance_id=instance_id,
            zone_id=zone_id,
            civilizations=civilizations,
            card_types=effective_types,
        ),
        _legal("ゾーンと確認済み条件に基づいてカードタイプを判定しました"),
    )


def _legal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)


def project_tamaseed_static_characteristics(
    *,
    instance_id: str,
    zone_id: str,
    battle_zone_id: str,
    civilizations: frozenset[str],
    printed_card_types: frozenset[str],
    base_power: int | None,
    base_ability_ids: frozenset[str],
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    power_modifiers: tuple[PowerModifier, ...],
    ability_modifiers: tuple[AbilityModifier, ...],
    creature_condition_met: bool | None = None,
    condition_verified: bool = False,
) -> tuple[StaticCharacteristicProjection | None, RuleDecision]:
    """Apply zone-dependent card types before evaluating static effects.

    This is the integration boundary between Q&A 49937 and the shared static
    characteristic projector. Effect predicates therefore see the current,
    verified type set rather than the printed type set. It remains a projection
    over caller-supplied verified facts, not a full game-state evaluator.
    """
    element, decision = project_tamaseed_creature_characteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        battle_zone_id=battle_zone_id,
        civilizations=civilizations,
        printed_card_types=printed_card_types,
        creature_condition_met=creature_condition_met,
        condition_verified=condition_verified,
    )
    if element is None:
        return None, decision
    projection = project_static_characteristics(
        element=element,
        base_power=base_power,
        base_ability_ids=base_ability_ids,
        effects=effects,
        source_zones=source_zones,
        power_modifiers=power_modifiers,
        ability_modifiers=ability_modifiers,
    )
    if projection is None:
        return None, _unknown("常在型効果の適用情報が不足または競合しています")
    return projection, decision
