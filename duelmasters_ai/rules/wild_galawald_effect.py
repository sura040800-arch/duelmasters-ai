"""Verified resolution sequence for Wild Galawald's leave-zone ability.

Card text and official Q&A 49942: during its controller's turn, when another
element leaves, untap this creature, the opponent chooses/discards one card,
then the controller may draw one. This module sequences those instructions;
replacement discovery, trigger discovery, and actual draw movement remain
owned by their dedicated systems.
"""
from dataclasses import dataclass, replace
from enum import Enum

from duelmasters_ai.game.state import GameState
from .discard_action import (DiscardResult, discard_one_from_own_hand,
                             discard_one_from_hand_with_replacement_window)
from .replacement_effects import ReplacementEventStatus, ReplacementWindow
from .replacement_application import apply_verified_zone_replacement
from .draw_process import DrawPhase, DrawProcess
from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue, TriggerStatus

TRIGGER_RULE_REFERENCE = "公式Q&A 49942: https://dm.takaratomy.co.jp/rule/qa/49942/"

SOURCE = (
    "公式カードテキスト / 公式Q&A 49942 / 総合ゲームルール Ver.1.55 "
    "606.2, 609.4, 701.7a-b, 114.1-114.6a / 公式裁定変更31661"
)


class WildGalawaldPhase(str, Enum):
    UNTAP_SOURCE = "untap_source"
    OPPONENT_DISCARD = "opponent_discard"
    OPTIONAL_DRAW = "optional_draw"
    DRAW_PROCESS = "draw_process"
    COMPLETE = "complete"


@dataclass(frozen=True)
class WildGalawaldResolution:
    controller_id: str
    opponent_id: str
    source_card_id: str
    trigger_id: str = ""
    phase: WildGalawaldPhase = WildGalawaldPhase.UNTAP_SOURCE
    discard_result: DiscardResult | None = None
    draw_process: DrawProcess | None = None


@dataclass(frozen=True)
class WildGalawaldStepResult:
    decision: RuleDecision
    resolution: WildGalawaldResolution
    game_state: GameState | None = None
    replacement_window: ReplacementWindow | None = None


def begin_wild_galawald_resolution(
    pending_trigger: PendingTrigger, *, controller_id: str, opponent_id: str,
    source_card_id: str, trigger_declared: bool,
) -> WildGalawaldStepResult:
    """Start only from the declared matching pending trigger."""
    if (
        not isinstance(pending_trigger, PendingTrigger)
        or type(trigger_declared) is not bool or not trigger_declared
        or not all(isinstance(x, str) and x.strip() for x in
                   (controller_id, opponent_id, source_card_id))
    ):
        return _start_unknown(controller_id, opponent_id, source_card_id,
                              "待機能力の宣言またはプレイヤー情報を確認できません")
    if (pending_trigger.status is not TriggerStatus.DECLARED
            or pending_trigger.rule_reference != TRIGGER_RULE_REFERENCE
            or pending_trigger.controller_id != controller_id
            or pending_trigger.source_card_id != source_card_id
            or controller_id == opponent_id):
        return _start_unknown(controller_id, opponent_id, source_card_id,
                              "宣言された待機能力と解決対象が一致しません")
    resolution = WildGalawaldResolution(controller_id, opponent_id, source_card_id, pending_trigger.trigger_id)
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL, "アンタップ処理から能力解決を開始します", SOURCE),
        resolution,
    )


def resolve_wild_galawald_untap(
    resolution: WildGalawaldResolution, game_state: GameState, *,
    battle_zone_id: str, source_controller_verified: bool,
) -> WildGalawaldStepResult:
    """Apply the first instruction to the exact source in the battle zone."""
    if not isinstance(resolution, WildGalawaldResolution) or resolution.phase is not WildGalawaldPhase.UNTAP_SOURCE:
        return _step_unknown(resolution, game_state, "アンタップ段階ではありません")
    if type(source_controller_verified) is not bool or not source_controller_verified:
        return _step_unknown(resolution, game_state, "能力のコントローラーを確認できません")
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return _step_unknown(resolution, game_state, "ゲーム状態の構造検査に失敗しています")
    if not isinstance(battle_zone_id, str) or not battle_zone_id.strip():
        return _step_unknown(resolution, game_state, "バトルゾーンを特定できません")
    zones = {z.zone_id: z for z in game_state.zones}
    zone = zones.get(battle_zone_id)
    if zone is None:
        return _step_unknown(resolution, game_state, "バトルゾーンが存在しません")
    index = next((i for i, card in enumerate(zone.cards)
                  if card.instance_id == resolution.source_card_id), None)
    if index is None:
        return _step_unknown(resolution, game_state, "能力の発生源がバトルゾーンにいません")
    cards = list(zone.cards)
    if cards[index].tapped:
        cards[index] = replace(cards[index], tapped=False)
        updated_zone = replace(zone, cards=tuple(cards))
        updated_zones = tuple(updated_zone if z.zone_id == battle_zone_id else z
                              for z in game_state.zones)
        game_state = replace(game_state, zones=updated_zones, revision=game_state.revision + 1)
    updated = replace(resolution, phase=WildGalawaldPhase.OPPONENT_DISCARD)
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL, "発生源をアンタップし、相手の手札を捨てる指示へ進みます", SOURCE),
        updated, game_state,
    )


def resolve_wild_galawald_discard(
    resolution: WildGalawaldResolution, game_state: GameState, *,
    hand_zone_id: str, graveyard_zone_id: str,
    selected_card_instance_id: str | None,
    effect_instruction_verified: bool, zone_identities_verified: bool,
    replacement_effects_checked: bool, no_replacement_applies: bool,
) -> WildGalawaldStepResult:
    """Resolve opponent-choice discard; an empty hand skips only this impossible instruction."""
    if not isinstance(resolution, WildGalawaldResolution) or resolution.phase is not WildGalawaldPhase.OPPONENT_DISCARD:
        return _step_unknown(resolution, game_state, "相手の手札を捨てる段階ではありません")
    result = discard_one_from_own_hand(
        game_state,
        affected_player_id=resolution.opponent_id,
        choosing_player_id=resolution.opponent_id,
        hand_zone_id=hand_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        selected_card_instance_id=selected_card_instance_id,
        effect_instruction_verified=effect_instruction_verified,
        zone_identities_verified=zone_identities_verified,
        replacement_effects_checked=replacement_effects_checked,
        no_replacement_applies=no_replacement_applies,
    )
    if result.decision.status is not DecisionStatus.LEGAL:
        return WildGalawaldStepResult(result.decision, resolution, game_state)
    updated = replace(resolution, phase=WildGalawaldPhase.OPTIONAL_DRAW,
                      discard_result=result)
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL, "捨てる指示を処理し、『その後』の任意ドローへ進みます", SOURCE),
        updated, result.game_state,
    )



def resolve_wild_galawald_discard_with_replacement_window(
    resolution: WildGalawaldResolution, game_state: GameState, *,
    hand_zone_id: str, graveyard_zone_id: str,
    selected_card_instance_id: str | None,
    replacement_window: ReplacementWindow | None,
    effect_instruction_verified: bool, zone_identities_verified: bool,
) -> WildGalawaldStepResult:
    """Resolve the discard through the shared replacement window.

    A non-empty hand requires a window for the exact selected physical card.
    If eligible replacements exist, the phase remains OPPONENT_DISCARD and
    the unchanged window is returned so the dedicated replacement resolver
    can act before this instruction is retried. An empty hand skips the
    impossible discard instruction without manufacturing a replacement event.
    """
    if (not isinstance(resolution, WildGalawaldResolution)
            or resolution.phase is not WildGalawaldPhase.OPPONENT_DISCARD):
        return _step_unknown(resolution, game_state, "相手の手札を捨てる段階ではありません")

    zones = {z.zone_id: z for z in game_state.zones} if isinstance(game_state, GameState) else {}
    hand = zones.get(hand_zone_id)
    if hand is not None and not hand.cards:
        return resolve_wild_galawald_discard(
            resolution, game_state,
            hand_zone_id=hand_zone_id, graveyard_zone_id=graveyard_zone_id,
            selected_card_instance_id=None,
            effect_instruction_verified=effect_instruction_verified,
            zone_identities_verified=zone_identities_verified,
            replacement_effects_checked=True, no_replacement_applies=True,
        )

    if not isinstance(replacement_window, ReplacementWindow):
        return _step_unknown(resolution, game_state,
                             "捨てるカードに対応する共通の置換ウィンドウがありません")
    discard = discard_one_from_hand_with_replacement_window(
        game_state,
        replacement_window=replacement_window,
        affected_player_id=resolution.opponent_id,
        choosing_player_id=resolution.opponent_id,
        hand_zone_id=hand_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        selected_card_instance_id=selected_card_instance_id,
        effect_instruction_verified=effect_instruction_verified,
        zone_identities_verified=zone_identities_verified,
    )
    if discard.decision.status is not DecisionStatus.LEGAL or discard.discard_result is None:
        return WildGalawaldStepResult(
            discard.decision, resolution, game_state, discard.replacement_window,
        )
    updated = replace(
        resolution, phase=WildGalawaldPhase.OPTIONAL_DRAW,
        discard_result=discard.discard_result,
    )
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "共通の置換確認後、捨てる指示を処理し任意ドローへ進みます", SOURCE),
        updated, discard.discard_result.game_state, discard.replacement_window,
    )



def resume_wild_galawald_after_replaced_discard(
    resolution: WildGalawaldResolution, game_state: GameState, *,
    replacement_window: ReplacementWindow,
    selected_card_instance_id: str,
    replacement_resolution_verified: bool,
) -> WildGalawaldStepResult:
    """Resume the unconditioned 'then' clause after a verified replaced discard.

    The replacement resolver must already have applied its outcome to
    GameState and marked the exact event REPLACED. Rule 609.4 means the
    original discard event did not occur; the card is therefore not recorded
    as discarded. Wild Galawald's following optional draw has no explicit
    reference to a successfully discarded card, so the official ruling
    change 31661 allows that later instruction to proceed.
    """
    def stop(reason):
        return WildGalawaldStepResult(
            RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE),
            resolution, game_state, replacement_window,
        )

    if (not isinstance(resolution, WildGalawaldResolution)
            or resolution.phase is not WildGalawaldPhase.OPPONENT_DISCARD):
        return stop("相手の手札を捨てる段階ではありません")
    if type(replacement_resolution_verified) is not bool or not replacement_resolution_verified:
        return stop("置換効果の適用結果が確認されていません")
    if not isinstance(replacement_window, ReplacementWindow):
        return stop("共通の置換ウィンドウを確認できません")
    event = replacement_window.event
    if not isinstance(selected_card_instance_id, str) or not selected_card_instance_id.strip():
        return stop("置換対象の物理カードを特定できません")
    if (event.status is not ReplacementEventStatus.REPLACED
            or not isinstance(event.subject_instance_id, str)
            or event.subject_instance_id != selected_card_instance_id
            or not isinstance(event.applied_replacement_id, str)
            or not event.applied_replacement_id.strip()
            or not isinstance(event.resulting_event_description, str)
            or not event.resulting_event_description.strip()):
        return stop("選択カードに対する置換済みイベントの記録が一致しません")
    if not isinstance(resolution.opponent_id, str) or not resolution.opponent_id.strip():
        return stop("影響を受けるプレイヤーを特定できません")
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("置換適用後のゲーム状態を検証できません")
    occurrences = [
        card for zone in game_state.zones for card in zone.cards
        if card.instance_id == selected_card_instance_id
    ]
    if len(occurrences) != 1 or occurrences[0].owner_id != resolution.opponent_id:
        return stop("置換適用後のカード位置または所有者を一意に確認できません")

    discard_result = DiscardResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "置換により元の捨てるイベントは発生せず、公式裁定に従って『その後』の任意ドローへ進みます",
            SOURCE,
        ),
        game_state,
        discarded_card_instance_id=None,
        actually_discarded=False,
    )
    updated = replace(
        resolution,
        phase=WildGalawaldPhase.OPTIONAL_DRAW,
        discard_result=discard_result,
    )
    return WildGalawaldStepResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "置換済みイベントを確認しました。捨てたカードとは扱わず、任意ドローへ進みます",
            SOURCE,
        ),
        updated, game_state, replacement_window,
    )



def apply_wild_galawald_discard_replacement(
    resolution: WildGalawaldResolution,
    game_state: GameState,
    *,
    replacement_window: ReplacementWindow,
    replacement_id: str,
    selected_card_instance_id: str,
    hand_zone_id: str,
    outcome_kind: str,
    resulting_event_description: str,
    replacement_outcome_verified: bool,
    destination_zone_id: str | None = None,
    destination_tapped: bool = False,
) -> WildGalawaldStepResult:
    """Commit a verified replacement outcome, then resume the 'then' clause."""
    if (not isinstance(resolution, WildGalawaldResolution)
            or resolution.phase is not WildGalawaldPhase.OPPONENT_DISCARD):
        return _step_unknown(resolution, game_state, "相手の手札を捨てる段階ではありません")
    applied = apply_verified_zone_replacement(
        game_state,
        replacement_window=replacement_window,
        replacement_id=replacement_id,
        player_id=resolution.opponent_id,
        card_instance_id=selected_card_instance_id,
        source_zone_id=hand_zone_id,
        outcome_kind=outcome_kind,
        resulting_event_description=resulting_event_description,
        replacement_outcome_verified=replacement_outcome_verified,
        destination_zone_id=destination_zone_id,
        destination_tapped=destination_tapped,
    )
    if applied.decision.status is not DecisionStatus.LEGAL:
        return WildGalawaldStepResult(
            applied.decision, resolution, game_state, replacement_window,
        )
    return resume_wild_galawald_after_replaced_discard(
        resolution, applied.game_state,
        replacement_window=applied.replacement_window,
        selected_card_instance_id=selected_card_instance_id,
        replacement_resolution_verified=True,
    )

def choose_wild_galawald_optional_draw(
    resolution: WildGalawaldResolution, *, choose_to_draw: bool,
) -> WildGalawaldStepResult:
    """The controller may decline; choosing draw delegates to the standard draw pipeline."""
    if not isinstance(resolution, WildGalawaldResolution) or resolution.phase is not WildGalawaldPhase.OPTIONAL_DRAW:
        return _step_unknown(resolution, None, "任意ドローを選ぶ段階ではありません")
    if type(choose_to_draw) is not bool:
        return _step_unknown(resolution, None, "ドローするかどうかの選択が不正です")
    if not choose_to_draw:
        updated = replace(resolution, phase=WildGalawaldPhase.COMPLETE)
        return WildGalawaldStepResult(
            RuleDecision(DecisionStatus.LEGAL, "任意ドローを行わず、能力解決を完了します", SOURCE),
            updated,
        )
    process = DrawProcess(player_id=resolution.controller_id)
    updated = replace(resolution, phase=WildGalawaldPhase.DRAW_PROCESS,
                      draw_process=process)
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL, "任意ドローを選択しました。通常の置換・ドロー誘発処理へ進みます", SOURCE),
        updated,
    )


def finish_wild_galawald_draw(
    resolution: WildGalawaldResolution, *, draw_process: DrawProcess,
) -> WildGalawaldStepResult:
    if not isinstance(resolution, WildGalawaldResolution) or resolution.phase is not WildGalawaldPhase.DRAW_PROCESS:
        return _step_unknown(resolution, None, "ドロー処理中ではありません")
    if not isinstance(draw_process, DrawProcess) or draw_process.player_id != resolution.controller_id or draw_process.phase is not DrawPhase.COMPLETE:
        return _step_unknown(resolution, None, "通常のドロー処理が完了していません")
    updated = replace(resolution, phase=WildGalawaldPhase.COMPLETE,
                      draw_process=draw_process)
    return WildGalawaldStepResult(
        RuleDecision(DecisionStatus.LEGAL, "ワイルド＝ガラワルドの能力解決が完了しました", SOURCE),
        updated,
    )



def complete_wild_galawald_trigger(
    queue: TriggerQueue, resolution: WildGalawaldResolution,
) -> tuple[RuleDecision, TriggerQueue]:
    """Mark the exact declared trigger resolved only after its card effect completes."""
    if not isinstance(queue, TriggerQueue) or not isinstance(resolution, WildGalawaldResolution):
        return RuleDecision(DecisionStatus.UNKNOWN, "待機能力キューまたは解決状態を確認できません", SOURCE), queue
    if resolution.phase is not WildGalawaldPhase.COMPLETE or not resolution.trigger_id.strip():
        return RuleDecision(DecisionStatus.UNKNOWN, "能力の全指示が完了していません", SOURCE), queue
    trigger = next((item for item in queue.triggers
                    if item.trigger_id == resolution.trigger_id), None)
    if (
        trigger is None or trigger.status is not TriggerStatus.DECLARED
        or trigger.controller_id != resolution.controller_id
        or trigger.source_card_id != resolution.source_card_id
        or trigger.rule_reference != TRIGGER_RULE_REFERENCE
    ):
        return RuleDecision(DecisionStatus.UNKNOWN, "解決対象と一致する宣言済み待機能力がありません", SOURCE), queue
    updated, decision = queue.mark_resolved(resolution.trigger_id)
    return decision, updated


def _start_unknown(controller_id, opponent_id, source_card_id, reason):
    safe = tuple(x if isinstance(x, str) else "" for x in
                 (controller_id, opponent_id, source_card_id))
    resolution = WildGalawaldResolution(*safe)
    return WildGalawaldStepResult(RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE), resolution)


def _step_unknown(resolution, game_state, reason):
    if not isinstance(resolution, WildGalawaldResolution):
        resolution = WildGalawaldResolution("", "", "")
    return WildGalawaldStepResult(RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE),
                                  resolution, game_state)
