"""Verified collection of battle-zone-entry triggered abilities.

Grounded in Comprehensive Rules Ver.1.55, 603.3 and 603.5a-603.5b.
This module does not parse card text or discover candidates. The caller must
supply a complete scan of abilities whose post-entry characteristics and
trigger conditions have already been verified.
"""
from dataclasses import dataclass

from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind, CardDefinition
from .status import DecisionStatus, RuleDecision
from .triggers import IconAbilitySnapshot, PendingTrigger, TriggerQueue

SOURCE = (
    "総合ゲームルール Ver.1.55: 603.3 / 603.5a / 603.5b; "
    "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf"
)


@dataclass(frozen=True)
class BattleZoneEntryEvent:
    event_id: str
    entered_card_instance_ids: tuple[str, ...]
    battle_zone_id: str
    movement_verified: bool


@dataclass(frozen=True)
class BattleZoneEntryTriggerCandidate:
    """One caller-verified triggered ability matching this entry event.

    ability_active_after_entry must account for continuous effects applied
    immediately as the card entered (603.5b). The caller also supplies the
    result of checking the trigger condition; no printed-text parsing occurs.
    """
    ability: AbilityDefinition
    source_card_instance_id: str
    controller_id: str
    source_in_battle_zone_after_event: bool
    ability_active_after_entry: bool
    trigger_condition_verified: bool
    trigger_condition_matched: bool
    icon_abilities_required: bool = False
    icon_abilities_verified: bool = False
    icon_ability_snapshots: tuple[IconAbilitySnapshot, ...] = ()
    # Stable identity of the effective Element when the source is composed.
    # If present, one candidate must represent the combined face, not each
    # physical component. The caller remains responsible for verifying it.
    source_element_id: str | None = None
    source_element_face_id: str | None = None
    source_element_identity_verified: bool = False


@dataclass(frozen=True)
class EffectiveFaceTriggerAbilityDiscovery:
    """Catalog-derived abilities on one explicitly verified effective face.

    This discovers printed ability definitions only. It does not interpret
    text, determine whether an ability is active, or decide whether its
    trigger condition matched the current event.
    """
    abilities: tuple[AbilityDefinition, ...]
    decision: RuleDecision


def discover_effective_face_triggered_abilities(
    *,
    card_definition: CardDefinition,
    effective_face_id: str,
) -> EffectiveFaceTriggerAbilityDiscovery:
    """Enumerate triggered abilities belonging to the effective face only.

    For a Dimension Super Creature, callers must pass the official combined
    face definition. Spell-side faces are never merged into this result.
    """
    source = "総合ゲームルール Ver.1.55: 823.2a / 603.5a"
    def stop(reason: str) -> EffectiveFaceTriggerAbilityDiscovery:
        return EffectiveFaceTriggerAbilityDiscovery(
            (), RuleDecision(DecisionStatus.UNKNOWN, reason, source)
        )

    if not isinstance(card_definition, CardDefinition) or card_definition.validate():
        return stop("カード定義または能力一覧を検証できません")
    if not isinstance(effective_face_id, str) or not effective_face_id.strip():
        return stop("現在の有効カード面を特定できません")
    matching_faces = tuple(
        face for face in card_definition.faces
        if face.face_id == effective_face_id
    )
    if len(matching_faces) != 1:
        return stop("カード定義内に指定された有効面が一意に存在しません")
    abilities = tuple(
        ability for ability in card_definition.abilities
        if ability.source_face_id == effective_face_id
        and ability.kind is AbilityKind.TRIGGERED
    )
    return EffectiveFaceTriggerAbilityDiscovery(
        abilities,
        RuleDecision(
            DecisionStatus.LEGAL,
            f"有効面に属する誘発型能力を{len(abilities)}件抽出しました。誘発条件の判定は未実施です",
            source,
        ),
    )


@dataclass(frozen=True)
class BattleZoneEntryTriggerCollection:
    queue: TriggerQueue
    added_trigger_ids: tuple[str, ...]
    decision: RuleDecision


def collect_battle_zone_entry_triggers(
    *,
    queue: TriggerQueue,
    event: BattleZoneEntryEvent,
    candidates: tuple[BattleZoneEntryTriggerCandidate, ...],
    candidate_scan_complete: bool,
) -> BattleZoneEntryTriggerCollection:
    """Queue every verified matching 'when a card enters the battle zone' ability.

    Per 603.5a, the candidate scan must include abilities on the cards that
    entered and other cards already in the battle zone. Per 603.5b, ability
    characteristics must be evaluated after immediate continuous effects.
    """
    def stop(reason: str) -> BattleZoneEntryTriggerCollection:
        return BattleZoneEntryTriggerCollection(
            queue, (), RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        )

    if not isinstance(queue, TriggerQueue):
        return stop("誘発待機キューを検証できません")
    if not isinstance(event, BattleZoneEntryEvent):
        return stop("バトルゾーン移動イベントを検証できません")
    if (
        not isinstance(event.event_id, str) or not event.event_id.strip()
        or not isinstance(event.battle_zone_id, str) or not event.battle_zone_id.strip()
        or not isinstance(event.entered_card_instance_ids, tuple)
        or not event.entered_card_instance_ids
        or any(not isinstance(value, str) or not value.strip()
               for value in event.entered_card_instance_ids)
        or len(set(event.entered_card_instance_ids)) != len(event.entered_card_instance_ids)
        or type(event.movement_verified) is not bool
        or type(candidate_scan_complete) is not bool
    ):
        return stop("移動イベントの情報または確認フラグが不正です")
    if not event.movement_verified or not candidate_scan_complete:
        return stop("移動の確定または全候補の走査が未完了です")
    if not isinstance(candidates, tuple) or any(
        not isinstance(item, BattleZoneEntryTriggerCandidate) for item in candidates
    ):
        return stop("誘発候補の形式が不正です")

    additions: list[PendingTrigger] = []
    local_ids: set[str] = set()
    for candidate in candidates:
        ability = candidate.ability
        if not isinstance(ability, AbilityDefinition) or ability.validate():
            return stop("候補能力の定義を検証できません")
        if ability.kind is not AbilityKind.TRIGGERED:
            return stop("誘発型能力以外が候補に含まれています")
        if any(not isinstance(value, str) or not value.strip() for value in (
            candidate.source_card_instance_id, candidate.controller_id,
        )):
            return stop("候補能力の発生源またはコントローラーを特定できません")
        flags = (
            candidate.source_in_battle_zone_after_event,
            candidate.ability_active_after_entry,
            candidate.trigger_condition_verified,
            candidate.trigger_condition_matched,
        )
        if any(type(flag) is not bool for flag in flags):
            return stop("候補能力の確認フラグが不正です")
        if not candidate.trigger_condition_verified:
            return stop("誘発条件の公式ルール判定が未確認です")
        if not candidate.source_in_battle_zone_after_event:
            continue
        if not candidate.ability_active_after_entry:
            continue
        if not candidate.trigger_condition_matched:
            continue

        if type(candidate.icon_abilities_required) is not bool or type(candidate.icon_abilities_verified) is not bool:
            return stop("アイコン能力の確認フラグが不正です")
        if not isinstance(candidate.icon_ability_snapshots, tuple) or any(
            not isinstance(item, IconAbilitySnapshot)
            for item in candidate.icon_ability_snapshots
        ):
            return stop("アイコン能力スナップショットの形式が不正です")
        if candidate.icon_abilities_required:
            if not candidate.icon_abilities_verified or not candidate.icon_ability_snapshots:
                return stop("603.3aのアイコン能力内容を誘発時点で確定できていません")
        elif candidate.icon_ability_snapshots:
            return stop("アイコン能力を伴わない候補にスナップショットが指定されています")

        composed_identity_supplied = any(value is not None for value in (
            candidate.source_element_id, candidate.source_element_face_id,
        ))
        if composed_identity_supplied:
            if (
                not isinstance(candidate.source_element_id, str)
                or not candidate.source_element_id.strip()
                or not isinstance(candidate.source_element_face_id, str)
                or not candidate.source_element_face_id.strip()
                or type(candidate.source_element_identity_verified) is not bool
                or not candidate.source_element_identity_verified
            ):
                return stop("合体エレメントの構成ID・有効面・実在性の確認が未完了です")
            if ability.source_face_id != candidate.source_element_face_id:
                return stop("誘発候補の能力面が合体エレメントの有効面と一致しません")
        elif candidate.source_element_identity_verified is not False:
            return stop("通常カード候補に合体エレメント確認フラグが指定されています")
        # A composed permanent has one effective source identity. This avoids
        # queuing a combined-face ability once for each physical component.
        # Repeated candidates for that same Element/ability collide below and
        # fail the whole collection atomically instead of double-triggering.
        effective_source_id = (
            candidate.source_element_id
            if composed_identity_supplied
            else candidate.source_card_instance_id
        )
        trigger_id = (
            f"zone-entry:{event.event_id}:"
            f"{effective_source_id}:{ability.ability_id}"
        )
        if trigger_id in local_ids or any(
            item.trigger_id == trigger_id for item in queue.triggers
        ):
            return stop("同一イベント・能力の誘発IDが重複しています")
        local_ids.add(trigger_id)
        additions.append(PendingTrigger(
            trigger_id=trigger_id,
            controller_id=candidate.controller_id,
            source_card_id=effective_source_id,
            rule_reference=SOURCE,
            icon_ability_snapshots=candidate.icon_ability_snapshots,
        ))

    updated = queue
    try:
        for trigger in additions:
            updated = updated.add(trigger)
    except ValueError:
        return stop("誘発待機キューへの追加に失敗しました")

    return BattleZoneEntryTriggerCollection(
        updated,
        tuple(item.trigger_id for item in additions),
        RuleDecision(
            DecisionStatus.LEGAL,
            f"公式確認済みのバトルゾーン出た時能力を{len(additions)}件待機状態にしました。効果解決は別処理です",
            SOURCE,
        ),
    )
