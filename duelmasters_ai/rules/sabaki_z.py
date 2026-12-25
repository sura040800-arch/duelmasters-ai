"Verified Sabaki Z declaration and discard after shield movement (509.5d)."
from dataclasses import dataclass

from duelmasters_ai.rules.discard_action import discard_one_from_own_hand
from duelmasters_ai.rules.shield_break import ShieldBreakFlow, ShieldBreakPhase
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 509.5d"


@dataclass(frozen=True)
class SabakiZCandidate:
    card_instance_id: str
    ability_id: str
    judgement_crest_type_verified: bool
    is_judgement_crest: bool
    came_from_broken_shield_verified: bool
    declaration_condition_verified: bool
    declaration_condition_matched: bool


@dataclass(frozen=True)
class SabakiZDeclarationResult:
    flow: ShieldBreakFlow
    game_state: object
    decision: RuleDecision


def declare_verified_sabaki_z(
    flow: ShieldBreakFlow,
    game_state,
    candidate: SabakiZCandidate,
    *,
    defender_id: str,
    hand_zone_id: str,
    graveyard_zone_id: str,
    expected_state_revision: int,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    zone_identities_verified: bool,
) -> SabakiZDeclarationResult:
    """Discard one verified Judgement Crest added by this shield break."""
    def stop(status, reason):
        return SabakiZDeclarationResult(flow, game_state, RuleDecision(status, reason, SOURCE))

    if flow.phase is not ShieldBreakPhase.DECLARE_SABAKI_Z:
        return stop(DecisionStatus.UNKNOWN, "509.5dのサバキZ宣言段階ではありません")
    if not isinstance(candidate, SabakiZCandidate):
        return stop(DecisionStatus.UNKNOWN, "サバキZ候補の形式が不正です")
    strings = (candidate.card_instance_id, candidate.ability_id, defender_id, hand_zone_id, graveyard_zone_id)
    if any(not isinstance(x, str) or not x.strip() for x in strings):
        return stop(DecisionStatus.UNKNOWN, "カード・能力・プレイヤー・ゾーンIDが不正です")
    flags = (
        candidate.judgement_crest_type_verified, candidate.is_judgement_crest,
        candidate.came_from_broken_shield_verified, candidate.declaration_condition_verified,
        candidate.declaration_condition_matched, replacement_effects_checked,
        no_replacement_applies, zone_identities_verified,
    )
    if any(type(x) is not bool for x in flags):
        return stop(DecisionStatus.UNKNOWN, "カード種類・宣言条件・置換効果・ゾーン確認値が不正です")
    if not candidate.judgement_crest_type_verified or not candidate.declaration_condition_verified:
        return stop(DecisionStatus.UNKNOWN, "裁きの紋章のカード種類または宣言条件を確認できていません")
    if not candidate.is_judgement_crest or not candidate.declaration_condition_matched:
        return stop(DecisionStatus.ILLEGAL, "裁きの紋章／サバキZ宣言条件を満たしていません")
    if not candidate.came_from_broken_shield_verified or candidate.card_instance_id not in flow.selected_shield_ids:
        return stop(DecisionStatus.ILLEGAL, "今回ブレイクして手札に加えたシールドではありません")
    if candidate.card_instance_id in flow.discarded_from_hand_card_instance_ids:
        return stop(DecisionStatus.ILLEGAL, "このカードは既に手札から捨てた扱いです")
    if candidate.ability_id in flow.sabaki_z_declared_ability_ids:
        return stop(DecisionStatus.ILLEGAL, "同じサバキZ能力は既に宣言されています")
    if type(expected_state_revision) is not int or expected_state_revision < 0:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態revisionが不正です")
    if getattr(game_state, "revision", None) != expected_state_revision:
        return stop(DecisionStatus.UNKNOWN, "宣言確認後にゲーム状態が変化しています")
    if not zone_identities_verified:
        return stop(DecisionStatus.UNKNOWN, "手札・墓地ゾーンの公式種別確認が未完了です")
    if not replacement_effects_checked or not no_replacement_applies:
        return stop(DecisionStatus.UNKNOWN, "捨てるカードへの置換効果が未確認または適用されます")

    moved = discard_one_from_own_hand(
        game_state, affected_player_id=defender_id, choosing_player_id=defender_id,
        hand_zone_id=hand_zone_id, graveyard_zone_id=graveyard_zone_id,
        selected_card_instance_id=candidate.card_instance_id,
        effect_instruction_verified=True, zone_identities_verified=True,
        replacement_effects_checked=True, no_replacement_applies=True,
    )
    if moved.decision.status is not DecisionStatus.LEGAL or not moved.actually_discarded:
        return stop(moved.decision.status, moved.decision.reason)

    updated_flow = ShieldBreakFlow(
        flow.phase, flow.shield_count_at_start, flow.break_count,
        flow.selected_shield_ids, flow.pre_break_trigger_count, flow.pre_break_resolved,
        flow.shield_ability_ids, flow.declared_shield_ability_ids,
        flow.resolved_shield_ability_ids,
        flow.discarded_from_hand_card_instance_ids + (candidate.card_instance_id,),
        flow.sabaki_z_declared_ability_ids + (candidate.ability_id,),
    )
    return SabakiZDeclarationResult(
        updated_flow, moved.game_state,
        RuleDecision(DecisionStatus.LEGAL,
            "裁きの紋章を手札から墓地へ捨て、サバキZを宣言しました。509.5eの解決待ちに追加しました",
            SOURCE),
    )
