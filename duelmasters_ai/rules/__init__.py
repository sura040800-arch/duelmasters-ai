"""Rules engine primitives."""

from .replacement_application import ReplacementApplicationResult, apply_verified_zone_replacement
from .eternal_ryusei_replacement import register_eternal_ryusei_discard_replacement, apply_eternal_ryusei_discard_replacement

from .card_text_ingestion import PrintedTextRecord, PrintedTextIngestion, TextRecordStatus, ingest_printed_text, promote_verified_ability
from .card_resolution import CardMoveResult, SimultaneousBottomDeckResult, move_resolved_card, move_three_cards_to_deck_bottom_simultaneously
from .quaon_gerdo_attack import QuaonGerdoAttackPlan, QuaonGerdoAttackResolution, plan_quaon_gerdo_attack_ability, resolve_quaon_gerdo_attack_ability
from .crossgear_action import CrossgearActionResult, cross_crossgear
from .castle_action import CastleActionResult, fortify_castle, resolve_fortified_shield_departure
from .weapon_action import (WeaponActionResult, attach_dragheart_weapon, detach_weapon_after_host_departure, resolve_single_weapon_state_based_action)
from .weapon_batch_action import WeaponBatchSBAResult, resolve_orphaned_weapons_batch
from .power_zero_sba import PowerZeroCreatureBatchResult, resolve_power_zero_creatures_batch
from .sba_cycle import SBAEvaluation, SBABatchApplication, SBACycleResult, run_sba_check_cycle
from .fortress_action import FortressActionResult, deploy_dragheart_fortress
from .dragheart_face_action import DragheartFaceResult, transform_dragheart_by_dragonbreak
from .dragon_escape_action import DragonEscapeResult, apply_dragon_escape_replacement
from .dragon_escape_window import DragonEscapeWindowResult, resolve_dragon_escape_in_window
from .card_play_resolution import CardPlayResolution, resolve_basic_card_play
from .effect_sequence import EffectResolutionSequence, EffectSequenceStatus
from .effect_ordering import EffectClass, EffectQueue, PendingEffect
from .effect_batches import BatchedPendingEffect, EffectBatchQueue
from .effect_resolution_scope import EffectResolutionScope, NestedActionKind, ResolutionPhase
from .battle_action import BattleCommitResult, commit_battle_losers
from .battle_flow import BattleFlow, BattlePhase
from .battle_trigger_window import BattleTriggerWindow
from .composition_effect_scope import selected_card_effect_targets, composition_element_effect_targets
from .dimension_cards import (DimensionCompositionResult, DimensionCellCharacteristics, QuaonGerdoLeaveReplacementPlan, QuaonGerdoSummonResult, execute_quaon_gerdo_assembly, evaluate_dimension_cell_standalone_execution, project_dimension_cell_characteristics, plan_quaon_gerdo_leave_replacement, quaon_gerdo_assembly_recipe, register_quaon_gerdo_composition, validate_quaon_gerdo_assembly)
from .block_flow import BlockFlow, BlockPhase
from .block_trigger_flow import BlockTriggerFlow, BlockTriggerPhase
from .attack_continuation import AttackContinuation, AttackContinuationPhase
from .mekreid_selection import MekreidCandidate, MekreidSelection, MekreidSelectionPhase, begin_two_race_w_mekreid_selection
from .tamaseed_creature_entry import TamaseedCreatureEntry, record_tamaseed_creature_entry
from .attack_target_action import AttackTargetResult, declare_target_from_state
from .attack_action import AttackTapResult, tap_declared_attacker
from .attack_declaration import AttackDeclaration, AttackPhase
from .attack_trigger_flow import AttackTriggerFlow, AttackTriggerPhase
from .attack_end_flow import AttackEndFlow, AttackEndPhase
from .shield_break import ShieldBreakFlow, ShieldBreakPhase
from .sabaki_z import SabakiZCandidate, SabakiZDeclarationResult, declare_verified_sabaki_z
from .card_execution import (CardExecution, ExecutionResult, ExecutionStage, declare_card_execution, mark_civilizations_paid, determine_execution_cost, mark_execution_mana_paid, mark_pre_execution_done, mark_card_executed)
from .draw_commit import DrawCommitResult, commit_processed_draw_to_hand
from .draw_process import DrawPhase, DrawProcess
from .discard_action import (DiscardResult, ReplacementAwareDiscardResult, discard_one_from_own_hand, discard_one_from_hand_with_replacement_window)
from .main_step_resolution import MainStepResolutionResult, resolve_paid_main_step_card
from .main_step_payment import MainStepPaymentResult, execute_main_step_payment
from .mana_payment import ManaPaymentResult, ManaSourceFacts, pay_mana_cost
from .mana_charge_action import ManaChargeActionResult, execute_mana_charge_action
from .registry import ActionProposal, RuleRegistry
from .proposal_evaluation import evaluate_proposal_for_state, evaluate_proposals_for_state
from .status import DecisionStatus, RuleDecision, unsupported
from .replacement_effects import (ReplacementCandidate, ReplacementEvent, ReplacementEventStatus, ReplacementWindow, MultiEventReplacementOption, MultiEventReplacementAssignment, MultiEventReplacementPlan, MultiEventReplacementWindow)
from .rule_precedence import InstructionPart, PrecedenceFacts, condition_was_attempted, evaluate_event_precedence, evaluate_instruction_parts
from .triggers import IconAbilitySnapshot, PendingTrigger, TriggerQueue, TriggerStatus
from .leave_zone_triggers import (ElementDepartureEvent, LeaveZoneTriggerEvaluation, evaluate_other_element_left_battle_zone_trigger)
from .battle_zone_entry_triggers import (BattleZoneEntryEvent, BattleZoneEntryTriggerCandidate, BattleZoneEntryTriggerCollection, collect_battle_zone_entry_triggers)
from .wild_galawald_effect import (WildGalawaldPhase, WildGalawaldResolution, WildGalawaldStepResult, begin_wild_galawald_resolution, resolve_wild_galawald_untap, resolve_wild_galawald_discard, choose_wild_galawald_optional_draw, finish_wild_galawald_draw, complete_wild_galawald_trigger, resolve_wild_galawald_discard_with_replacement_window, resume_wild_galawald_after_replaced_discard, apply_wild_galawald_discard_replacement)
from .turn_advance import TurnAdvanceResult, advance_integrated_turn
from .turn_steps import DrawStepFacts, ManaChargeFacts, evaluate_draw_step, evaluate_mana_charge
from .turn_start import TurnStartUntapResult, UntapCardFacts, evaluate_turn_start_untap
from .turn_start_flow import TurnStartFlow, TurnStartPhase
from .turn_start_triggers import TurnStartTriggerResult, declare_turn_start_trigger
from .continuous_effect_conflicts import (AbilitySuppressionEffect, SuppressionSourceKind, SuppressionResolution, resolve_self_suppression, resolve_mutual_suppression)

__all__ = ["apply_eternal_ryusei_discard_replacement", "register_eternal_ryusei_discard_replacement", "BattleZoneEntryEvent", "BattleZoneEntryTriggerCandidate", "BattleZoneEntryTriggerCollection", "collect_battle_zone_entry_triggers", "TamaseedCreatureEntry", "record_tamaseed_creature_entry", "MekreidCandidate", "MekreidSelection", "MekreidSelectionPhase", "begin_two_race_w_mekreid_selection", "AttackContinuation", "AttackContinuationPhase", "BattleCommitResult", "commit_battle_losers", "AttackTargetResult", "declare_target_from_state", "AttackTapResult", "tap_declared_attacker", "TurnAdvanceResult", "advance_integrated_turn", "DrawCommitResult", "commit_processed_draw_to_hand", "PrintedTextRecord", "PrintedTextIngestion", "TextRecordStatus", "ingest_printed_text", "promote_verified_ability", "CardMoveResult", "SimultaneousBottomDeckResult", "move_resolved_card", "move_three_cards_to_deck_bottom_simultaneously", "QuaonGerdoAttackPlan", "QuaonGerdoAttackResolution", "plan_quaon_gerdo_attack_ability", "resolve_quaon_gerdo_attack_ability", "CrossgearActionResult", "cross_crossgear", "CastleActionResult", "fortify_castle", "resolve_fortified_shield_departure", "WeaponActionResult", "attach_dragheart_weapon", "detach_weapon_after_host_departure", "resolve_single_weapon_state_based_action", "WeaponBatchSBAResult", "resolve_orphaned_weapons_batch", "PowerZeroCreatureBatchResult", "resolve_power_zero_creatures_batch", "SBAEvaluation", "SBABatchApplication", "SBACycleResult", "run_sba_check_cycle", "FortressActionResult", "deploy_dragheart_fortress", "DragheartFaceResult", "transform_dragheart_by_dragonbreak", "DragonEscapeResult", "apply_dragon_escape_replacement", "DragonEscapeWindowResult", "resolve_dragon_escape_in_window", "CardPlayResolution", "resolve_basic_card_play", "EffectResolutionSequence", "EffectSequenceStatus", "EffectClass", "EffectQueue", "PendingEffect", "BatchedPendingEffect", "EffectBatchQueue", "EffectResolutionScope", "NestedActionKind", "ResolutionPhase", "BattleFlow", "BattlePhase", "BattleTriggerWindow", "selected_card_effect_targets", "composition_element_effect_targets", "DimensionCompositionResult", "QuaonGerdoLeaveReplacementPlan", "QuaonGerdoSummonResult", "execute_quaon_gerdo_assembly", "evaluate_dimension_cell_standalone_execution", "DimensionCellCharacteristics", "project_dimension_cell_characteristics", "plan_quaon_gerdo_leave_replacement", "quaon_gerdo_assembly_recipe", "register_quaon_gerdo_composition", "validate_quaon_gerdo_assembly", "BlockFlow", "BlockPhase", "BlockTriggerFlow", "BlockTriggerPhase", "AttackDeclaration", "AttackPhase", "AttackTriggerFlow", "AttackTriggerPhase", "AttackEndFlow", "AttackEndPhase", "ShieldBreakFlow", "ShieldBreakPhase", "SabakiZCandidate", "SabakiZDeclarationResult", "declare_verified_sabaki_z", "CardExecution", "ExecutionResult", "ExecutionStage", "declare_card_execution", "mark_civilizations_paid", "determine_execution_cost", "mark_execution_mana_paid", "mark_pre_execution_done", "mark_card_executed", "DrawPhase", "DrawProcess", "DiscardResult", "ReplacementAwareDiscardResult", "discard_one_from_own_hand", "discard_one_from_hand_with_replacement_window", "MainStepResolutionResult", "resolve_paid_main_step_card", "MainStepPaymentResult", "execute_main_step_payment", "ManaPaymentResult", "ManaSourceFacts", "pay_mana_cost", "ManaChargeActionResult", "execute_mana_charge_action", "ActionProposal", "evaluate_proposal_for_state", "evaluate_proposals_for_state", "DecisionStatus", "PendingTrigger", "IconAbilitySnapshot", "RuleDecision", "RuleRegistry", "TriggerQueue", "TriggerStatus", "ElementDepartureEvent", "LeaveZoneTriggerEvaluation", "evaluate_other_element_left_battle_zone_trigger", "DrawStepFacts", "ManaChargeFacts", "evaluate_draw_step", "evaluate_mana_charge", "TurnStartAdvanceResult", "advance_after_turn_start", "TurnStartSession", "TurnStartSessionResult", "begin_turn_start", "resolve_session_silent_skill", "collect_session_turn_start_triggers", "resolve_session_turn_start_trigger", "TurnStartUntapResult", "UntapCardFacts", "evaluate_turn_start_untap", "TurnStartFlow", "TurnStartPhase", "TurnStartTriggerResult", "declare_turn_start_trigger", "unsupported", "ReplacementCandidate", "ReplacementEvent", "ReplacementEventStatus", "ReplacementWindow", "MultiEventReplacementOption", "MultiEventReplacementAssignment", "MultiEventReplacementPlan", "MultiEventReplacementWindow", "InstructionPart", "PrecedenceFacts", "condition_was_attempted", "evaluate_event_precedence", "evaluate_instruction_parts", "AbilitySuppressionEffect", "SuppressionSourceKind", "SuppressionResolution", "resolve_self_suppression", "resolve_mutual_suppression", "WildGalawaldPhase", "WildGalawaldResolution", "WildGalawaldStepResult", "begin_wild_galawald_resolution", "resolve_wild_galawald_untap", "resolve_wild_galawald_discard", "choose_wild_galawald_optional_draw", "finish_wild_galawald_draw", "complete_wild_galawald_trigger", "resolve_wild_galawald_discard_with_replacement_window", "resume_wild_galawald_after_replaced_discard", "apply_wild_galawald_discard_replacement"]
