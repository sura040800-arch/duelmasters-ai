"""Explicit, fail-closed evaluators for Comprehensive Rules 101.1-101.3a.

These functions resolve only caller-supplied, independently verified facts.
They do not parse card text or infer whether an effect applies.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.54 101.1-101.3a"


@dataclass(frozen=True)
class PrecedenceFacts:
    """Verified facts for one proposed event.

    A card_effect_overrides_rule means the card text directly conflicts with
    a game rule for this exact event. ignore_cannot_effects means a verified
    effect explicitly ignores the applicable 'cannot' effect.
    """
    event_id: str
    facts_verified: bool
    card_effect_allows: bool | None = None
    rule_allows: bool | None = None
    can_effect_applies: bool | None = None
    cannot_effect_applies: bool | None = None
    ignore_cannot_effects: bool = False
    card_effect_overrides_rule: bool = False


@dataclass(frozen=True)
class InstructionPart:
    part_id: str
    can_perform: bool | None
    applicability_verified: bool


def evaluate_event_precedence(facts: PrecedenceFacts) -> RuleDecision:
    """Apply 101.1 and 101.2 to a single precisely identified event."""
    if not facts.event_id.strip() or not facts.facts_verified:
        return _unknown("イベントまたは適用事実を確認できていません")
    required = (facts.card_effect_allows, facts.rule_allows,
                facts.can_effect_applies, facts.cannot_effect_applies)
    if any(value is None for value in required):
        return _unknown("カード効果・ルール・可能/不可能効果の適用有無が未確定です")

    # 101.1: a card instruction overrides a directly conflicting rule,
    # but only for the specifically identified situation.
    rule_allows = facts.rule_allows
    if facts.card_effect_overrides_rule and facts.card_effect_allows:
        rule_allows = True

    # 101.2: an explicit ignore effect removes the applicable cannot effect.
    cannot_effect = facts.cannot_effect_applies and not facts.ignore_cannot_effects

    # A cannot-effect beats a can-effect. Card text can nevertheless
    # override a cannot-rule under 101.1 (represented above).
    if cannot_effect:
        return RuleDecision(DecisionStatus.ILLEGAL,
                            "適用中の「できない」効果が優先します", SOURCE)
    if facts.can_effect_applies:
        return RuleDecision(DecisionStatus.LEGAL,
                            "適用が確認された「できる」効果により実行可能です", SOURCE)
    if rule_allows:
        return RuleDecision(DecisionStatus.LEGAL, "確認済みのルール上実行可能です", SOURCE)
    return RuleDecision(DecisionStatus.ILLEGAL, "確認済みのルール上実行できません", SOURCE)


def evaluate_instruction_parts(parts: tuple[InstructionPart, ...]) -> tuple[RuleDecision, tuple[str, ...]]:
    """Apply 101.3: perform all verified-performable instruction parts.

    The returned identifiers are a plan only; execution and game-state
    mutation belong to the effect executor, which is not implemented here.
    """
    if not parts:
        return _unknown("効果の指示部分が特定されていません"), ()
    ids = [part.part_id for part in parts]
    if any(not value.strip() for value in ids) or len(ids) != len(set(ids)):
        return _unknown("指示部分IDが空または重複しています"), ()
    if any(not part.applicability_verified or part.can_perform is None for part in parts):
        return _unknown("指示の適用可否または実行可能性が未確認です"), ()
    executable = tuple(part.part_id for part in parts if part.can_perform)
    if not executable:
        return RuleDecision(DecisionStatus.LEGAL,
                            "実行可能な指示部分はありません。実行可能部分なしとして処理します", SOURCE), ()
    return RuleDecision(DecisionStatus.LEGAL,
                        "実行可能と確認された指示部分をすべて実行対象にします", SOURCE), executable


def condition_was_attempted(*, attempt_verified: bool, outcome_succeeded: bool | None) -> RuleDecision:
    """Apply 101.3a: an attempted condition action triggers regardless of outcome."""
    if not attempt_verified or outcome_succeeded is None:
        return _unknown("条件行為を試みた事実を確認できていません")
    return RuleDecision(DecisionStatus.LEGAL,
                        "条件行為を試みたため条件成立として扱います（結果は問いません）", SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
