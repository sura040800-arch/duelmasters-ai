"""Quaon Gerdo attack-trigger collection from verified attack declarations.

The collector binds the official combined-face ability to one composed Element.
It never parses card text or guesses whether the ability is active/matched;
those event-time facts must be supplied as verified inputs.
"""
from dataclasses import dataclass

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, ZoneKind
from .attack_declaration import AttackDeclaration, AttackPhase
from .dimension_cards import discover_quaon_gerdo_effective_triggered_abilities
from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue

SOURCE = (
    "公式カード情報《境界主クゥオーン・ゲルド》 / "
    "総合ゲームルール Ver.1.55 506.3a・603.3 / 823.2a"
)
QUAON_GERDO_ATTACK_TEXT = (
    "このクリーチャーが攻撃する時、相手は、自身のエレメントを１つと、"
    "手札とマナゾーンにある自身のカードを１枚ずつ選び、"
    "それらを好きな順序で山札の下に置く。"
)


@dataclass(frozen=True)
class QuaonGerdoAttackTriggerResult:
    queue: TriggerQueue
    trigger_id: str | None
    decision: RuleDecision


def collect_quaon_gerdo_attack_trigger(
    game_state,
    *,
    catalog: CardCatalog,
    queue: TriggerQueue,
    composition_id: str,
    battle_zone_id: str,
    attack_event_id: str,
    attack_declaration_verified: bool,
    declaration_snapshot_verified: bool,
    ability_active_at_declaration: bool,
    trigger_condition_verified: bool,
    trigger_condition_matched: bool,
) -> QuaonGerdoAttackTriggerResult:
    """Queue the one official attack ability for one verified composed attacker."""
    def stop(reason: str, status: DecisionStatus = DecisionStatus.UNKNOWN):
        return QuaonGerdoAttackTriggerResult(
            queue, None, RuleDecision(status, reason, SOURCE)
        )

    if not isinstance(queue, TriggerQueue):
        return stop("誘発待機キューを検証できません")
    if not isinstance(catalog, CardCatalog):
        return stop("公式カード定義カタログを検証できません")
    if not all(isinstance(value, str) and value.strip() for value in (
        composition_id, battle_zone_id, attack_event_id,
    )):
        return stop("構成ID・バトルゾーン・攻撃イベントIDを特定できません")
    flags = (
        attack_declaration_verified,
        declaration_snapshot_verified,
        ability_active_at_declaration,
        trigger_condition_verified,
        trigger_condition_matched,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop("攻撃宣言または誘発条件の確認値が不正です")
    if not attack_declaration_verified or not declaration_snapshot_verified:
        return stop("506.3aに必要な攻撃クリーチャー指定時点の確認が未完了です")
    if not trigger_condition_verified:
        return stop("攻撃時能力の誘発条件を公式ルールに基づき確認できていません")
    if not ability_active_at_declaration or not trigger_condition_matched:
        return QuaonGerdoAttackTriggerResult(
            queue, None,
            RuleDecision(DecisionStatus.LEGAL, "攻撃宣言時点で能力は誘発条件を満たしていません", SOURCE),
        )

    discovered = discover_quaon_gerdo_effective_triggered_abilities(
        game_state,
        catalog=catalog,
        composition_id=composition_id,
        battle_zone_id=battle_zone_id,
    )
    if discovered.decision.status is not DecisionStatus.LEGAL:
        return stop(discovered.decision.reason)

    matching = tuple(
        ability for ability in discovered.abilities
        if ability.printed_text == QUAON_GERDO_ATTACK_TEXT
    )
    if len(matching) != 1:
        return stop("合体後の公式有効面からクゥオーン・ゲルドの攻撃時能力を一意に特定できません")
    ability = matching[0]
    composition = next(
        item for item in game_state.compositions
        if item.composition_id == composition_id
    )
    trigger_id = f"attack:{attack_event_id}:{composition_id}:{ability.ability_id}"
    if any(item.trigger_id == trigger_id for item in queue.triggers):
        return stop("同じ攻撃イベントの能力は既に待機登録されています")
    try:
        updated = queue.add(PendingTrigger(
            trigger_id=trigger_id,
            controller_id=composition.controller_id,
            source_card_id=composition_id,
            rule_reference=SOURCE,
        ))
    except (TypeError, ValueError):
        return stop("攻撃時能力を誘発待機キューへ登録できません")
    return QuaonGerdoAttackTriggerResult(
        updated,
        trigger_id,
        RuleDecision(
            DecisionStatus.LEGAL,
            "合体エレメント1体の攻撃時能力を1件だけ待機状態にしました。効果解決は別処理です",
            SOURCE,
        ),
    )



def collect_quaon_gerdo_attack_trigger_from_declaration(
    game_state: GameState,
    declaration: AttackDeclaration,
    *,
    catalog: CardCatalog,
    queue: TriggerQueue,
    battle_zone_id: str,
    attack_event_id: str,
    ability_active_at_declaration: bool,
) -> QuaonGerdoAttackTriggerResult:
    """Derive the attack event from a completed declaration and tapped live Element.

    Unlike the low-level collector, callers cannot assert that an attack happened
    merely by passing boolean verification flags. The declaration must identify
    this exact composition, and all four official physical components must be
    present and tapped in the same verified battle zone. Ability activity at
    declaration remains explicit because continuous-effect evaluation is not
    yet represented by GameState.
    """
    def stop(reason: str, status: DecisionStatus = DecisionStatus.UNKNOWN):
        return QuaonGerdoAttackTriggerResult(
            queue, None, RuleDecision(status, reason, SOURCE)
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("攻撃後のゲーム状態を検証できません")
    if not isinstance(declaration, AttackDeclaration):
        return stop("攻撃宣言記録を検証できません")
    if declaration.phase is not AttackPhase.DECLARED:
        return stop("攻撃先まで確定した攻撃宣言ではありません")
    if declaration.attacker_id is None or not declaration.attacker_id.strip():
        return stop("攻撃クリーチャーを特定できません")
    if not isinstance(ability_active_at_declaration, bool):
        return stop("攻撃宣言時点の能力有効性を確認できません")
    if not all(isinstance(value, str) and value.strip() for value in (
        battle_zone_id, attack_event_id, declaration.target_id or "",
    )):
        return stop("攻撃先・バトルゾーン・攻撃イベントを特定できません")

    compositions = tuple(
        item for item in game_state.compositions
        if item.composition_id == declaration.attacker_id
    )
    if len(compositions) != 1:
        return stop("宣言された攻撃者が一意な合体エレメントではありません")
    composition = compositions[0]
    if (
        composition.structure_kind != "dimension_super_creature"
        or composition.controller_id != game_state.active_player_id
        or len(composition.component_instance_ids) != 4
        or len(set(composition.component_instance_ids)) != 4
    ):
        return stop("攻撃者がターンプレイヤーの4枚構成ディメンジョン・クリーチャーではありません")

    zones = tuple(z for z in game_state.zones if z.zone_id == battle_zone_id)
    if len(zones) != 1 or zones[0].kind is not ZoneKind.BATTLE:
        return stop("攻撃後のバトルゾーンを確認できません")
    cards = {card.instance_id: card for card in zones[0].cards}
    if any(
        instance_id not in cards or not cards[instance_id].tapped
        for instance_id in composition.component_instance_ids
    ):
        return stop("攻撃宣言に対応する構成4枚のタップ状態を確認できません")

    return collect_quaon_gerdo_attack_trigger(
        game_state,
        catalog=catalog,
        queue=queue,
        composition_id=composition.composition_id,
        battle_zone_id=battle_zone_id,
        attack_event_id=attack_event_id,
        attack_declaration_verified=True,
        declaration_snapshot_verified=True,
        ability_active_at_declaration=ability_active_at_declaration,
        trigger_condition_verified=True,
        trigger_condition_matched=True,
    )
