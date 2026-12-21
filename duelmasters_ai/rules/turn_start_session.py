"""Stateful coordinator for the ordered turn-start procedure.

This connects the GameState untap mutation to the existing turn-start ordering
flow. Card-specific Silent Skill and triggered effects remain externally
resolved and must be explicitly confirmed; this coordinator never invents them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor

from .status import DecisionStatus, RuleDecision
from .turn_start import UntapCardFacts
from .turn_start_action import execute_turn_start_untap
from .turn_start_flow import TurnStartFlow, TurnStartPhase


@dataclass(frozen=True)
class TurnStartSession:
    game_state: GameState
    flow: TurnStartFlow = TurnStartFlow()


@dataclass(frozen=True)
class TurnStartSessionResult:
    decision: RuleDecision
    session: TurnStartSession


def begin_turn_start(
    session: TurnStartSession,
    turn: TurnCursor,
    *,
    turn_player_id: str,
    cards: tuple[UntapCardFacts, ...],
    selected_untap_card_ids: tuple[str, ...],
    silent_skill_declined_card_ids: tuple[str, ...] = (),
    complete_snapshot_and_effect_checks_verified: bool,
) -> TurnStartSessionResult:
    if session.flow.phase is not TurnStartPhase.UNTAP_SELECTION:
        return TurnStartSessionResult(
            RuleDecision(DecisionStatus.UNKNOWN, "このターン開始セッションではアンタップ処理済みです", "総合ゲームルール Ver.1.55 501.1"),
            session,
        )
    action = execute_turn_start_untap(
        session.game_state, turn,
        turn_player_id=turn_player_id,
        cards=cards,
        selected_untap_card_ids=selected_untap_card_ids,
        silent_skill_declined_card_ids=silent_skill_declined_card_ids,
        complete_snapshot_and_effect_checks_verified=complete_snapshot_and_effect_checks_verified,
    )
    if action.decision.status is not DecisionStatus.LEGAL:
        return TurnStartSessionResult(action.decision, session)
    from .turn_start import TurnStartUntapResult
    flow, decision = session.flow.submit_untap_result(TurnStartUntapResult(
        action.decision, action.untapped_card_ids, action.silent_skill_pending_card_ids
    ))
    if decision.status is not DecisionStatus.LEGAL:
        return TurnStartSessionResult(decision, session)
    return TurnStartSessionResult(decision, TurnStartSession(action.game_state, flow))


def resolve_session_silent_skill(
    session: TurnStartSession, card_id: str, *, effect_resolution_confirmed: bool
) -> TurnStartSessionResult:
    flow, decision = session.flow.resolve_silent_skill(
        card_id, effect_resolution_confirmed=effect_resolution_confirmed
    )
    return TurnStartSessionResult(
        decision, TurnStartSession(session.game_state, flow) if decision.status is DecisionStatus.LEGAL else session
    )


def collect_session_turn_start_triggers(
    session: TurnStartSession, *, count: int, detection_complete: bool, eligibility_verified: bool
) -> TurnStartSessionResult:
    flow, decision = session.flow.collect_turn_start_triggers(
        count=count, detection_complete=detection_complete, eligibility_verified=eligibility_verified
    )
    return TurnStartSessionResult(
        decision, TurnStartSession(session.game_state, flow) if decision.status is DecisionStatus.LEGAL else session
    )


def resolve_session_turn_start_trigger(
    session: TurnStartSession, *, resolution_confirmed: bool
) -> TurnStartSessionResult:
    flow, decision = session.flow.resolve_turn_start_trigger(
        resolution_confirmed=resolution_confirmed
    )
    return TurnStartSessionResult(
        decision, TurnStartSession(session.game_state, flow) if decision.status is DecisionStatus.LEGAL else session
    )
