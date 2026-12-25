"""Explicit 509.5a-509.5c shield-ability declaration collection.

The module does not infer keywords from card text. A complete, card-specific
scan must provide verified declaration candidates and reveal facts.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision
from .shield_break import ShieldBreakFlow, ShieldBreakPhase

SOURCE = "総合ゲームルール Ver.1.55 509.5a-509.5c"


class ShieldAbilityKind(str, Enum):
    S_TRIGGER = "s_trigger"
    G_STRIKE = "g_strike"
    S_BACK = "s_back"


@dataclass(frozen=True)
class ShieldAbilityCandidate:
    shield_instance_id: str
    ability_id: str
    kind: ShieldAbilityKind
    ability_text_verified: bool
    declaration_condition_verified: bool
    declaration_condition_matched: bool
    card_revealed_to_opponent: bool


@dataclass(frozen=True)
class ShieldAbilityDeclarationCollection:
    declared_ability_ids: tuple[str, ...]
    s_back_shield_instance_ids: tuple[str, ...]
    decision: RuleDecision


@dataclass(frozen=True)
class ShieldAbilityDeclarationFlow:
    flow: ShieldBreakFlow
    collection: ShieldAbilityDeclarationCollection


def collect_broken_shield_ability_declarations(
    *,
    selected_shield_instance_ids: tuple[str, ...],
    candidates: tuple[ShieldAbilityCandidate, ...],
    complete_card_scan_verified: bool,
) -> ShieldAbilityDeclarationCollection:
    """Collect all matching S-Trigger, G-Strike and S-Back declarations.

    The caller supplies one candidate per printed ability on each revealed
    shield. Every eligible declaration is returned together; no order is
    chosen here. A single shield cannot be assigned conflicting declaration
    routes by this conservative implementation.
    """
    def stop(reason: str) -> ShieldAbilityDeclarationCollection:
        return ShieldAbilityDeclarationCollection(
            (), (), RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        )

    if type(complete_card_scan_verified) is not bool or not complete_card_scan_verified:
        return stop("ブレイク対象全カードの能力走査が完了していません")
    if (not isinstance(selected_shield_instance_ids, tuple)
        or not selected_shield_instance_ids
        or any(not isinstance(x, str) or not x.strip() for x in selected_shield_instance_ids)
        or len(set(selected_shield_instance_ids)) != len(selected_shield_instance_ids)):
        return stop("ブレイク対象シールドIDが不正または重複しています")
    if not isinstance(candidates, tuple) or any(
        not isinstance(x, ShieldAbilityCandidate) for x in candidates
    ):
        return stop("シールド由来能力候補の形式が不正です")

    selected = set(selected_shield_instance_ids)
    seen_candidate_keys = set()
    matching_by_shield: dict[str, list[ShieldAbilityCandidate]] = {
        card_id: [] for card_id in selected_shield_instance_ids
    }
    for item in candidates:
        if not isinstance(item.kind, ShieldAbilityKind):
            return stop("S・トリガー／G・ストライク／S・バック以外または不明な能力種別です")
        if (not isinstance(item.shield_instance_id, str)
            or item.shield_instance_id not in selected
            or not isinstance(item.ability_id, str) or not item.ability_id.strip()):
            return stop("能力候補がブレイク対象カードに紐付いていません")
        key = (item.shield_instance_id, item.ability_id, item.kind)
        if key in seen_candidate_keys:
            return stop("同じカード・能力の候補が重複しています")
        seen_candidate_keys.add(key)
        flags = (
            item.ability_text_verified,
            item.declaration_condition_verified,
            item.declaration_condition_matched,
            item.card_revealed_to_opponent,
        )
        if any(type(flag) is not bool for flag in flags):
            return stop("能力・宣言条件・公開状態の確認値が不正です")
        if not item.ability_text_verified or not item.declaration_condition_verified:
            return stop("能力テキストまたは宣言条件を確認できていません")
        if item.declaration_condition_matched and not item.card_revealed_to_opponent:
            return stop("宣言対象カードを相手に公開したことを確認できていません")
        if item.declaration_condition_matched:
            matching_by_shield[item.shield_instance_id].append(item)

    declared_ids = []
    s_back_ids = []
    for shield_id, matches in matching_by_shield.items():
        if len(matches) > 1:
            return stop("同一シールドに複数の宣言候補が該当しています。カード個別裁定と選択関係の確認が必要です")
        if not matches:
            continue
        item = matches[0]
        declaration_id = f"shield:{shield_id}:{item.ability_id}:{item.kind.value}"
        declared_ids.append(declaration_id)
        if item.kind is ShieldAbilityKind.S_BACK:
            s_back_ids.append(shield_id)

    return ShieldAbilityDeclarationCollection(
        tuple(declared_ids), tuple(s_back_ids),
        RuleDecision(
            DecisionStatus.LEGAL,
            f"ブレイクシールドから宣言可能な能力を{len(declared_ids)}件同時に特定しました。解決順は後段で選択します",
            SOURCE,
        ),
    )


def declare_verified_broken_shield_abilities(
    flow: ShieldBreakFlow,
    *,
    selected_shield_instance_ids: tuple[str, ...],
    candidates: tuple[ShieldAbilityCandidate, ...],
    complete_card_scan_verified: bool,
) -> ShieldAbilityDeclarationFlow:
    """Connect complete shield scan to the 509.5 declaration phase."""
    failed = ShieldAbilityDeclarationCollection(
        (), (), RuleDecision(DecisionStatus.UNKNOWN, "シールド能力宣言を確認できません", SOURCE)
    )
    if flow.phase is not ShieldBreakPhase.DECLARE_SHIELD_ABILITIES:
        return ShieldAbilityDeclarationFlow(flow, ShieldAbilityDeclarationCollection(
            (), (), RuleDecision(DecisionStatus.UNKNOWN, "シールド能力の宣言段階ではありません", SOURCE)
        ))
    if (not isinstance(selected_shield_instance_ids, tuple)
        or selected_shield_instance_ids != flow.selected_shield_ids):
        return ShieldAbilityDeclarationFlow(flow, ShieldAbilityDeclarationCollection(
            (), (), RuleDecision(DecisionStatus.UNKNOWN, "宣言対象シールドがブレイク対象と一致しません", SOURCE)
        ))
    collection = collect_broken_shield_ability_declarations(
        selected_shield_instance_ids=selected_shield_instance_ids,
        candidates=candidates,
        complete_card_scan_verified=complete_card_scan_verified,
    )
    if collection.decision.status is not DecisionStatus.LEGAL:
        return ShieldAbilityDeclarationFlow(flow, collection)
    updated, decision = flow.declare_shield_abilities(
        collection.declared_ability_ids,
        declarations_verified=True,
        shield_move_ids_verified=True,
    )
    if decision.status is not DecisionStatus.LEGAL:
        return ShieldAbilityDeclarationFlow(flow, ShieldAbilityDeclarationCollection(
            (), (), decision
        ))
    return ShieldAbilityDeclarationFlow(updated, collection)



def commit_collected_shield_ability_movement(
    flow: ShieldBreakFlow,
    game_state,
    collection: ShieldAbilityDeclarationCollection,
    *,
    defender_id: str,
    shield_zone_id: str,
    hand_zone_id: str,
    graveyard_zone_id: str,
    destination_by_shield: tuple[tuple[str, str], ...],
    expected_state_revision: int,
    replacement_effects_checked: bool,
    no_unresolved_replacement: bool,
    zone_identities_checked: bool,
):
    """Commit movement using the S-Back IDs from the verified declaration scan."""
    from .shield_break import commit_verified_broken_shield_movement

    if not isinstance(collection, ShieldAbilityDeclarationCollection):
        return flow, game_state, RuleDecision(
            DecisionStatus.UNKNOWN, "検証済みシールド能力宣言の結果がありません", SOURCE
        )
    if collection.decision.status is not DecisionStatus.LEGAL:
        return flow, game_state, collection.decision
    if flow.declared_shield_ability_ids != collection.declared_ability_ids:
        return flow, game_state, RuleDecision(
            DecisionStatus.UNKNOWN, "ShieldBreakFlowと能力宣言結果が一致しません", SOURCE
        )
    return commit_verified_broken_shield_movement(
        flow, game_state,
        defender_id=defender_id,
        shield_zone_id=shield_zone_id,
        hand_zone_id=hand_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        destination_by_shield=destination_by_shield,
        s_back_shield_instance_ids=collection.s_back_shield_instance_ids,
        s_back_declarations_verified=True,
        expected_state_revision=expected_state_revision,
        declarations_complete=True,
        replacement_effects_checked=replacement_effects_checked,
        no_unresolved_replacement=no_unresolved_replacement,
        zone_identities_checked=zone_identities_checked,
    )
