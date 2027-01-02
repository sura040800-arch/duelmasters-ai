"""Bind factory-issued event-time ability snapshots to Quaon Gerdo attack triggers.

This adapter checks the snapshot factory marker and binds it to the exact
attack event and composed attacker. The marker does not authenticate the
snapshot inputs; upstream official-card/effect interpretation remains required.
This adapter does not calculate continuous effects.
"""
from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState
from duelmasters_ai.rules.ability_event_snapshot import AbilityEventSnapshot
from duelmasters_ai.rules.attack_declaration import AttackDeclaration
from duelmasters_ai.rules.quaon_gerdo_attack_triggers import (
    QuaonGerdoAttackTriggerResult,
    QUAON_GERDO_ATTACK_TEXT,
    collect_quaon_gerdo_attack_trigger_from_declaration,
)
from duelmasters_ai.rules.dimension_cards import discover_quaon_gerdo_effective_triggered_abilities
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision
from duelmasters_ai.rules.triggers import TriggerQueue


SOURCE = (
    "公式カード情報《境界主クゥオーン・ゲルド》 / "
    "総合ゲームルール Ver.1.55 506.3a・603.3・608.1-608.3"
)


def collect_quaon_gerdo_attack_trigger_from_snapshot(
    game_state: GameState,
    declaration: AttackDeclaration,
    *,
    catalog: CardCatalog,
    queue: TriggerQueue,
    battle_zone_id: str,
    attack_event_id: str,
    ability_snapshot: AbilityEventSnapshot,
) -> QuaonGerdoAttackTriggerResult:
    """Collect only when the factory-issued snapshot contains the ability.

The caller must still ensure the snapshot inputs were derived from verified
official card data and rules. Until that upstream trust boundary exists, this
adapter is not an end-to-end proof of official-rule correctness.
"""
    def stop(reason: str) -> QuaonGerdoAttackTriggerResult:
        return QuaonGerdoAttackTriggerResult(
            queue, None, RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("攻撃時点のゲーム状態を検証できません")
    if not isinstance(declaration, AttackDeclaration):
        return stop("攻撃宣言記録を検証できません")
    if declaration.attacker_id is None or not declaration.attacker_id.strip():
        return stop("攻撃者を特定できません")
    if (
        not isinstance(ability_snapshot, AbilityEventSnapshot)
        or not ability_snapshot.is_verified()
    ):
        return stop("検証済みの能力スナップショットがありません")
    if (
        ability_snapshot.subject_instance_id != declaration.attacker_id
        or ability_snapshot.event_id != attack_event_id
    ):
        return stop("能力スナップショットがこの攻撃者・攻撃イベントに対応していません")

    discovered = discover_quaon_gerdo_effective_triggered_abilities(
        game_state,
        catalog=catalog,
        composition_id=declaration.attacker_id,
        battle_zone_id=battle_zone_id,
    )
    if discovered.decision.status is not DecisionStatus.LEGAL:
        return stop(discovered.decision.reason)
    matching = tuple(
        ability for ability in discovered.abilities
        if ability.printed_text == QUAON_GERDO_ATTACK_TEXT
    )
    if len(matching) != 1:
        return stop("公式合体面の攻撃時能力を一意に特定できません")
    active = ability_snapshot.has_ability(matching[0].ability_id)
    if active is None:
        return stop("イベント時点スナップショットから能力の有効性を判定できません")

    return collect_quaon_gerdo_attack_trigger_from_declaration(
        game_state,
        declaration,
        catalog=catalog,
        queue=queue,
        battle_zone_id=battle_zone_id,
        attack_event_id=attack_event_id,
        ability_active_at_declaration=active,
    )
