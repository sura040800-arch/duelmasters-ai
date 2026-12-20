"""Connect Dragon Escape to the shared 101.5 replacement window."""
from dataclasses import dataclass

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState
from .dragon_escape_action import DragonEscapeResult, apply_dragon_escape_replacement
from .replacement_effects import ReplacementEventStatus, ReplacementWindow
from .status import DecisionStatus, RuleDecision
from .weapon_batch_action import resolve_orphaned_weapons_batch

SOURCE = "総合ゲームルール Ver.1.55 101.5-101.5b; 807.1b"


@dataclass(frozen=True)
class DragonEscapeWindowResult:
    decision: RuleDecision
    game_state: GameState
    replacement_window: ReplacementWindow
    events: tuple[str, ...] = ()


def resolve_dragon_escape_in_window(
    game_state: GameState, *, replacement_window: ReplacementWindow,
    replacement_id: str, card_catalog: CardCatalog,
    card_instance_id: str, battle_zone_id: str, target_face_id: str,
    dragon_escape_ability_id: str,
    would_leave_event_verified: bool,
    dragon_escape_condition_verified: bool,
    weapon_host_instance_id: str | None = None,
    weapon_host_verified: bool = False,
    orphaned_weapon_sba_verified: bool = False,
    orphaned_weapon_graveyard_replacements_checked: bool = False,
    orphaned_weapon_graveyard_replacement_present: bool = False,
    graveyard_zone_ids_by_owner: dict[str, str] | None = None,
    super_dimension_zone_ids_by_owner: dict[str, str] | None = None,
) -> DragonEscapeWindowResult:
    """Apply Dragon Escape only through a currently selectable 101.5 candidate.

    The caller must register the candidate only after verifying that this
    card's Dragon Escape ability applies to this exact would-leave event.
    Window changes are committed only if the face transition also succeeds.
    """
    def stop(status, reason):
        return DragonEscapeWindowResult(
            RuleDecision(status, reason, SOURCE), game_state, replacement_window)

    event = replacement_window.event
    if event.status is not ReplacementEventStatus.OPEN:
        return stop(DecisionStatus.UNKNOWN, "この離脱イベントは既に置換済み、または完了しています")
    if event.subject_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換ウィンドウの対象カードと龍回避カードが一致しません")
    if not would_leave_event_verified or not dragon_escape_condition_verified:
        return stop(DecisionStatus.UNKNOWN, "離脱イベントとカード固有の龍回避条件の確認が必要です")

    candidates = [x for x in replacement_window.candidates
                  if x.replacement_id == replacement_id]
    if len(candidates) != 1:
        return stop(DecisionStatus.UNKNOWN, "指定された龍回避候補が置換ウィンドウにありません")
    candidate = candidates[0]
    if candidate.source_card_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換候補の発生源カードが龍回避カードと一致しません")

    eligibility, choices = replacement_window.eligible_choices()
    if eligibility.status is not DecisionStatus.LEGAL:
        return stop(eligibility.status, eligibility.reason)
    if replacement_id not in choices:
        return stop(DecisionStatus.ILLEGAL, "101.5bの優先順でこの龍回避候補は選択できません")

    decision, selected_window = replacement_window.apply(
        replacement_id,
        replacement_outcome_verified=True,
        resulting_event_description="龍回避により、バトルゾーンを離れるかわりに低コスト面へ裏返す",
    )
    if decision.status is not DecisionStatus.LEGAL:
        return stop(decision.status, decision.reason)

    orphaned_weapon_ids = tuple(
        a.weapon_instance_id for a in game_state.weapon_attachments
        if a.host_instance_id == card_instance_id
    )
    action: DragonEscapeResult = apply_dragon_escape_replacement(
        game_state,
        card_catalog=card_catalog,
        card_instance_id=card_instance_id,
        battle_zone_id=battle_zone_id,
        target_face_id=target_face_id,
        dragon_escape_ability_id=dragon_escape_ability_id,
        would_leave_event_verified=True,
        dragon_escape_condition_verified=True,
        selected_in_replacement_window=True,
        event_already_replaced=False,
        weapon_host_instance_id=weapon_host_instance_id,
        weapon_host_verified=weapon_host_verified,
    )
    if action.decision.status is not DecisionStatus.LEGAL:
        return stop(action.decision.status, action.decision.reason)

    final_state = action.game_state
    events = list(action.events)
    if orphaned_weapon_ids:
        if graveyard_zone_ids_by_owner is None or super_dimension_zone_ids_by_owner is None:
            return stop(DecisionStatus.UNKNOWN,
                        "龍回避で装備先を失ったウエポンの墓地・超次元ゾーン指定がありません")
        batch = resolve_orphaned_weapons_batch(
            final_state,
            weapon_instance_ids=orphaned_weapon_ids,
            battle_zone_id=battle_zone_id,
            graveyard_zone_ids_by_owner=graveyard_zone_ids_by_owner,
            super_dimension_zone_ids_by_owner=super_dimension_zone_ids_by_owner,
            all_single_weapon_conditions_verified=orphaned_weapon_sba_verified,
            all_graveyard_replacements_checked=orphaned_weapon_graveyard_replacements_checked,
            any_graveyard_replacement_present=orphaned_weapon_graveyard_replacement_present,
        )
        if batch.decision.status is not DecisionStatus.LEGAL:
            return stop(batch.decision.status, batch.decision.reason)
        final_state = batch.game_state
        events.extend(batch.events)

    return DragonEscapeWindowResult(action.decision, final_state,
                                    selected_window, tuple(events))
