"""Shield-break sequencing from Comprehensive Game Rules Ver.1.55, 509.1-509.5.

All card abilities, shield identities, and trigger declarations are supplied as verified facts.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision
from .card_resolution import move_broken_shields_after_declarations

SOURCE = "総合ゲームルール Ver.1.55 509.1-509.5"


class ShieldBreakPhase(str, Enum):
    CHECK_DIRECT_ATTACK = "check_direct_attack"
    CHOOSE_SHIELDS = "choose_shields"
    PRE_BREAK_TRIGGERS = "pre_break_triggers"
    BREAK_SHIELDS = "break_shields"
    DECLARE_SHIELD_ABILITIES = "declare_shield_abilities"
    MOVE_SHIELDS = "move_shields"
    DECLARE_SABAKI_Z = "declare_sabaki_z"
    RESOLVE_SHIELD_ABILITIES = "resolve_shield_abilities"
    COMPLETE = "complete"
    DIRECT_ATTACK_WIN = "direct_attack_win"


@dataclass(frozen=True)
class ShieldBreakFlow:
    phase: ShieldBreakPhase = ShieldBreakPhase.CHECK_DIRECT_ATTACK
    shield_count_at_start: int = 0
    break_count: int = 0
    selected_shield_ids: tuple[str, ...] = ()
    pre_break_trigger_count: int | None = None
    pre_break_resolved: int = 0
    shield_ability_ids: tuple[str, ...] = ()
    declared_shield_ability_ids: tuple[str, ...] = ()
    resolved_shield_ability_ids: tuple[str, ...] = ()
    discarded_from_hand_card_instance_ids: tuple[str, ...] = ()
    sabaki_z_declared_ability_ids: tuple[str, ...] = ()
    priority_shield_ability_ids: tuple[str, ...] = ()
    priority_shield_batches: tuple[tuple[str, ...], ...] = ()

    def check_direct_attack(self, *, attack_target_unchanged: bool,
                            defender_shield_count_verified: bool,
                            defender_shield_count: int):
        if self.phase is not ShieldBreakPhase.CHECK_DIRECT_ATTACK:
            return self, _unknown("ダイレクトアタックステップの確認段階ではありません")
        if not defender_shield_count_verified or defender_shield_count < 0:
            return self, _unknown("相手のシールド枚数を確認できていません")
        if attack_target_unchanged and defender_shield_count == 0:
            return ShieldBreakFlow(ShieldBreakPhase.DIRECT_ATTACK_WIN), _legal(
                "シールド0枚へのダイレクトアタックによる勝利条件を確認しました")
        if not attack_target_unchanged:
            return self, _unknown("攻撃先が変更されているため、この処理では扱えません")
        return ShieldBreakFlow(ShieldBreakPhase.CHOOSE_SHIELDS,
                               shield_count_at_start=defender_shield_count), _legal(
            "シールドブレイク数の決定へ進みます")

    def choose_breaker(self, *, breaker_abilities_verified: bool,
                       chosen_break_count: int, shield_ids: tuple[str, ...],
                       shield_selection_verified: bool):
        if self.phase is not ShieldBreakPhase.CHOOSE_SHIELDS:
            return self, _unknown("ブレイク数とシールドを選ぶ段階ではありません")
        if not breaker_abilities_verified or not shield_selection_verified:
            return self, _unknown("ブレイカー能力またはシールド選択の適正性が未確認です")
        if chosen_break_count <= 0 or chosen_break_count > self.shield_count_at_start:
            return self, _unknown("ブレイク枚数がシールド枚数と整合しません")
        if len(shield_ids) != chosen_break_count or len(set(shield_ids)) != len(shield_ids):
            return self, _unknown("ブレイクするシールドの選択数が不正または重複しています")
        return ShieldBreakFlow(ShieldBreakPhase.PRE_BREAK_TRIGGERS,
                               self.shield_count_at_start, chosen_break_count,
                               tuple(shield_ids), 0), _legal(
            "ブレイク数と対象シールドを確定しました")

    def choose_quaon_gerdo_world_breaker(
        self,
        *,
        shield_ids: tuple[str, ...],
        shield_list_verified: bool,
        world_breaker_text_verified: bool,
        world_breaker_selected: bool,
        competing_breaker_choice_resolved: bool,
    ):
        """Select every current opposing shield for Quaon Gerdo's World Breaker.

        The caller must verify the printed keyword and that World Breaker is
        the selected breaker ability under 509.2c. The exact current shield
        identities are required; no guessed count or partial selection is
        accepted.
        """
        if self.phase is not ShieldBreakPhase.CHOOSE_SHIELDS:
            return self, _unknown("ワールド・ブレイカーを選択する段階ではありません")
        flags = (
            shield_list_verified,
            world_breaker_text_verified,
            world_breaker_selected,
            competing_breaker_choice_resolved,
        )
        if any(type(flag) is not bool for flag in flags) or not all(flags):
            return self, _unknown(
                "公式ワールド・ブレイカー能力、選択状態、他のブレイカー能力との選択、シールド一覧の確認が完了していません"
            )
        if (
            not isinstance(shield_ids, tuple)
            or any(not isinstance(value, str) or not value.strip() for value in shield_ids)
            or len(shield_ids) != self.shield_count_at_start
            or len(set(shield_ids)) != len(shield_ids)
        ):
            return self, _unknown(
                "ワールド・ブレイカーでは相手の現在のシールド全てを一意に指定する必要があります"
            )
        return self.choose_breaker(
            breaker_abilities_verified=True,
            chosen_break_count=self.shield_count_at_start,
            shield_ids=shield_ids,
            shield_selection_verified=True,
        )

    def collect_pre_break_triggers(self, *, detection_complete: bool, count: int):
        if self.phase is not ShieldBreakPhase.PRE_BREAK_TRIGGERS:
            return self, _unknown("ブレイク前能力の収集段階ではありません")
        if not detection_complete or count < 0:
            return self, _unknown("ブレイク前能力を完全に検出できていません")
        phase = ShieldBreakPhase.BREAK_SHIELDS if count == 0 else ShieldBreakPhase.PRE_BREAK_TRIGGERS
        return ShieldBreakFlow(phase, self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids, count, 0), _legal(
            "ブレイク前能力の待機数を記録しました")

    def resolve_pre_break_trigger(self, *, resolution_confirmed: bool,
                                  newly_detected_count: int = 0):
        if self.phase is not ShieldBreakPhase.PRE_BREAK_TRIGGERS or self.pre_break_trigger_count is None:
            return self, _unknown("ブレイク前能力の解決段階ではありません")
        if not resolution_confirmed or newly_detected_count < 0:
            return self, _unknown("能力の解決または新規誘発を確認できていません")
        resolved = self.pre_break_resolved + 1
        total = self.pre_break_trigger_count + newly_detected_count
        phase = ShieldBreakPhase.BREAK_SHIELDS if resolved == total else ShieldBreakPhase.PRE_BREAK_TRIGGERS
        return ShieldBreakFlow(phase, self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids, total, resolved), _legal(
            "ブレイク前能力の解決を記録しました")

    def break_selected_shields(self, *, simultaneous_break_verified: bool):
        if self.phase is not ShieldBreakPhase.BREAK_SHIELDS:
            return self, _unknown("シールドをブレイクする段階ではありません")
        if not simultaneous_break_verified:
            return self, _unknown("選択したシールドの同時ブレイクを確認できていません")
        return ShieldBreakFlow(ShieldBreakPhase.DECLARE_SHIELD_ABILITIES,
                               self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids), _legal(
            "選択済みシールドのブレイクを記録しました")

    def declare_shield_abilities(self, ability_ids: tuple[str, ...], *,
                                 declarations_verified: bool,
                                 shield_move_ids_verified: bool):
        if self.phase is not ShieldBreakPhase.DECLARE_SHIELD_ABILITIES:
            return self, _unknown("シールド由来能力の宣言段階ではありません")
        if not declarations_verified or not shield_move_ids_verified:
            return self, _unknown("S・トリガー等の宣言または対象カードを確認できていません")
        if len(set(ability_ids)) != len(ability_ids) or any(not x.strip() for x in ability_ids):
            return self, _unknown("宣言能力IDが重複または不正です")
        return ShieldBreakFlow(ShieldBreakPhase.MOVE_SHIELDS,
                               self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids, self.pre_break_trigger_count,
                               self.pre_break_resolved, tuple(ability_ids),
                               tuple(ability_ids)), _legal(
            "シールド由来能力の宣言を記録しました")

    def move_shields_to_hand(self, *, all_unreplaced_shields_moved: bool,
                             sabaki_z_ids: tuple[str, ...] = ()):
        if self.phase is not ShieldBreakPhase.MOVE_SHIELDS:
            return self, _unknown("ブレイクしたシールドを移動する段階ではありません")
        if not all_unreplaced_shields_moved:
            return self, _unknown("置換後のシールド移動が完了していません")
        if not isinstance(sabaki_z_ids, tuple) or any(
            not isinstance(x, str) or not x.strip() for x in sabaki_z_ids
        ) or len(set(sabaki_z_ids)) != len(sabaki_z_ids) or sabaki_z_ids:
            return self, _unknown("サバキZは509.5dの手札移動後専用処理が未完了のため、この段階では宣言できません")
        return ShieldBreakFlow(ShieldBreakPhase.DECLARE_SABAKI_Z,
                               self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids, self.pre_break_trigger_count,
                               self.pre_break_resolved, self.shield_ability_ids,
                               self.declared_shield_ability_ids,
                               self.resolved_shield_ability_ids,
                               self.discarded_from_hand_card_instance_ids), _legal(
            "シールド移動を記録しました。次に509.5dのサバキZ確認を行います")

    def complete_sabaki_z_declaration_scan(
        self, *, scan_complete: bool, sabaki_z_ability_ids: tuple[str, ...]
    ):
        """Advance to 509.5e after a complete scan and all chosen declarations.

        Every declared Sabaki Z must already have a verified hand-to-graveyard
        discard recorded by the dedicated declaration resolver.
        """
        if self.phase is not ShieldBreakPhase.DECLARE_SABAKI_Z:
            return self, _unknown("サバキZ確認段階ではありません")
        if type(scan_complete) is not bool or not scan_complete:
            return self, _unknown("手札に加わった全カードのサバキZ確認が未完了です")
        if (not isinstance(sabaki_z_ability_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in sabaki_z_ability_ids)
            or len(set(sabaki_z_ability_ids)) != len(sabaki_z_ability_ids)):
            return self, _unknown("サバキZ能力ID一覧が不正です")
        if sabaki_z_ability_ids != self.sabaki_z_declared_ability_ids:
            return self, _unknown("サバキZ宣言一覧と実際の宣言処理が一致しません")
        all_declared = self.declared_shield_ability_ids + tuple(
            x for x in self.sabaki_z_declared_ability_ids
            if x not in self.declared_shield_ability_ids
        )
        # 509.5e resolves only abilities that were actually declared.
        # An empty declaration scan has nothing to resolve, so complete now.
        next_phase = (
            ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES
            if all_declared else ShieldBreakPhase.COMPLETE
        )
        return ShieldBreakFlow(
            next_phase,
            self.shield_count_at_start, self.break_count,
            self.selected_shield_ids, self.pre_break_trigger_count,
            self.pre_break_resolved, all_declared,
            all_declared, self.resolved_shield_ability_ids,
            self.discarded_from_hand_card_instance_ids,
            self.sabaki_z_declared_ability_ids,
        ), _legal(
            "509.5dの宣言を確定しました。宣言済み能力がある場合のみ509.5eの解決へ進みます"
        )

    def enqueue_new_shield_abilities_during_resolution(
        self, ability_ids: tuple[str, ...], *, declarations_verified: bool
    ):
        """Place newly declared shield abilities ahead of older pending ones.

        Comprehensive Game Rules Ver.1.55 101.4g: shield abilities newly
        waiting during resolution of an S-Trigger/S-Back/G-Strike/Sabaki Z
        resolve before abilities that were already waiting. The currently
        resolving effect is not interrupted; call this after its resolution
        has completed and the new declarations have been verified.
        """
        if self.phase is not ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES:
            return self, _unknown("シールド由来能力の解決中ではありません")
        if type(declarations_verified) is not bool or not declarations_verified:
            return self, _unknown("新たなシールド由来能力の宣言を確認できていません")
        if (
            not isinstance(ability_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in ability_ids)
            or len(set(ability_ids)) != len(ability_ids)
        ):
            return self, _unknown("新たな宣言能力ID一覧が不正です")
        if set(ability_ids).intersection(self.declared_shield_ability_ids):
            return self, _unknown("新たな宣言能力に既存の能力IDが含まれています")
        if not ability_ids:
            return self, _legal("新たに待機したシールド由来能力はありません")
        pending = tuple(
            x for x in self.declared_shield_ability_ids
            if x not in self.resolved_shield_ability_ids
        )
        # A newly waiting batch forms the highest-priority tier. If an earlier
        # 101.4g batch is still pending, keep it behind this newer batch.
        existing_batches = self.priority_shield_batches
        if not existing_batches and self.priority_shield_ability_ids:
            # Backward-compatible state created before batch boundaries existed.
            existing_batches = (tuple(
                x for x in self.priority_shield_ability_ids
                if x not in self.resolved_shield_ability_ids
            ),)
        remaining_batches = tuple(
            tuple(x for x in batch if x not in self.resolved_shield_ability_ids)
            for batch in existing_batches
        )
        remaining_batches = tuple(batch for batch in remaining_batches if batch)
        updated_batches = (ability_ids,) + remaining_batches
        updated_priority = tuple(x for batch in updated_batches for x in batch)
        updated_declared = (
            self.resolved_shield_ability_ids + ability_ids + pending
        )
        return ShieldBreakFlow(
            ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES,
            self.shield_count_at_start, self.break_count,
            self.selected_shield_ids, self.pre_break_trigger_count,
            self.pre_break_resolved, updated_declared,
            updated_declared, self.resolved_shield_ability_ids,
            self.discarded_from_hand_card_instance_ids,
            self.sabaki_z_declared_ability_ids,
            updated_priority,
            updated_batches,
        ), _legal(
            "総合ゲームルール101.4gに従い、新たに待機した能力を既存の未解決能力より先に処理します"
        )

    def resolve_shield_ability(self, ability_id: str, *, resolution_confirmed: bool):
        if self.phase is not ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES:
            return self, _unknown("シールド由来能力の解決段階ではありません")
        if ability_id not in self.declared_shield_ability_ids or ability_id in self.resolved_shield_ability_ids:
            return self, _unknown("宣言されていない、または解決済みの能力です")
        active_priority_batch = (
            self.priority_shield_batches[0]
            if self.priority_shield_batches
            else self.priority_shield_ability_ids
        )
        if active_priority_batch and ability_id not in active_priority_batch:
            return self, _unknown("101.4gにより、最も新しく待機したシールド由来能力グループを先に解決する必要があります")
        if not resolution_confirmed:
            return self, _unknown("能力の解決完了を確認できていません")
        resolved = self.resolved_shield_ability_ids + (ability_id,)
        remaining_batches = self.priority_shield_batches
        if remaining_batches:
            first_remaining = tuple(x for x in remaining_batches[0] if x != ability_id)
            remaining_batches = ((first_remaining,) if first_remaining else ()) + remaining_batches[1:]
        remaining_priority = tuple(x for batch in remaining_batches for x in batch)
        phase = (ShieldBreakPhase.COMPLETE if len(resolved) == len(self.declared_shield_ability_ids)
                 else ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        return ShieldBreakFlow(phase, self.shield_count_at_start, self.break_count,
                               self.selected_shield_ids, self.pre_break_trigger_count,
                               self.pre_break_resolved, self.shield_ability_ids,
                               self.declared_shield_ability_ids, resolved,
                               self.discarded_from_hand_card_instance_ids,
                               self.sabaki_z_declared_ability_ids,
                               remaining_priority,
                               remaining_batches), _legal(
            "シールド由来能力の解決を記録しました")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)


def prepare_quaon_gerdo_shield_break(
    *,
    attack_target_unchanged: bool,
    defender_shield_ids: tuple[str, ...],
    shield_list_verified: bool,
    world_breaker_text_verified: bool,
    world_breaker_selected: bool,
    competing_breaker_choice_resolved: bool,
) -> tuple[ShieldBreakFlow, RuleDecision]:
    """Connect Quaon Gerdo's direct-attack check to its World Breaker selection.

    The current verified shield identities determine the count. With zero
    shields, the ordinary direct-attack win path is returned. Otherwise,
    every shield must be selected for the World Breaker break.
    """
    if (
        not isinstance(defender_shield_ids, tuple)
        or any(not isinstance(value, str) or not value.strip()
               for value in defender_shield_ids)
        or len(defender_shield_ids) != len(set(defender_shield_ids))
    ):
        return ShieldBreakFlow(), _unknown("相手のシールド一覧が不正または重複しています")

    flow, decision = ShieldBreakFlow().check_direct_attack(
        attack_target_unchanged=attack_target_unchanged,
        defender_shield_count_verified=shield_list_verified,
        defender_shield_count=len(defender_shield_ids),
    )
    if decision.status is not DecisionStatus.LEGAL:
        return flow, decision
    if flow.phase is ShieldBreakPhase.DIRECT_ATTACK_WIN:
        return flow, decision
    return flow.choose_quaon_gerdo_world_breaker(
        shield_ids=defender_shield_ids,
        shield_list_verified=shield_list_verified,
        world_breaker_text_verified=world_breaker_text_verified,
        world_breaker_selected=world_breaker_selected,
        competing_breaker_choice_resolved=competing_breaker_choice_resolved,
    )



def commit_verified_broken_shield_movement(
    flow: ShieldBreakFlow,
    game_state,
    *,
    defender_id: str,
    shield_zone_id: str,
    hand_zone_id: str,
    graveyard_zone_id: str,
    destination_by_shield: tuple[tuple[str, str], ...],
    s_back_shield_instance_ids: tuple[str, ...] = (),
    s_back_declarations_verified: bool = False,
    expected_state_revision: int,
    declarations_complete: bool,
    replacement_effects_checked: bool,
    no_unresolved_replacement: bool,
    zone_identities_checked: bool,
    sabaki_z_ids: tuple[str, ...] = (),
):
    """Commit the selected shield movement to GameState and advance the flow.

    The shield identities come from the already-verified attack flow, not
    from a second caller-supplied selection. Sabaki Z declarations are added
    only after the cards have actually reached the hand.
    """
    if flow.phase is not ShieldBreakPhase.MOVE_SHIELDS:
        return flow, game_state, _unknown("ブレイクシールドの移動段階ではありません")
    if (not isinstance(sabaki_z_ids, tuple)
        or any(not isinstance(x, str) or not x.strip() for x in sabaki_z_ids)
        or len(set(sabaki_z_ids)) != len(sabaki_z_ids)
        or sabaki_z_ids):
        return flow, game_state, _unknown("サバキZは509.5dの手札移動後専用処理が未完了のため、この段階では宣言できません")

    moved = move_broken_shields_after_declarations(
        game_state,
        defender_id=defender_id,
        shield_zone_id=shield_zone_id,
        hand_zone_id=hand_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        selected_shield_instance_ids=flow.selected_shield_ids,
        destination_by_shield=destination_by_shield,
        s_back_shield_instance_ids=s_back_shield_instance_ids,
        s_back_declarations_verified=s_back_declarations_verified,
        expected_state_revision=expected_state_revision,
        declarations_complete=declarations_complete,
        replacement_effects_checked=replacement_effects_checked,
        no_unresolved_replacement=no_unresolved_replacement,
        zone_identities_checked=zone_identities_checked,
    )
    if moved.decision.status is not DecisionStatus.LEGAL:
        return flow, game_state, moved.decision

    all_abilities = flow.declared_shield_ability_ids
    next_flow = ShieldBreakFlow(
        ShieldBreakPhase.DECLARE_SABAKI_Z,
        flow.shield_count_at_start,
        flow.break_count,
        flow.selected_shield_ids,
        flow.pre_break_trigger_count,
        flow.pre_break_resolved,
        all_abilities,
        all_abilities,
        (),
        moved.discarded_from_hand_card_instance_ids,
        (),
    )
    return next_flow, moved.game_state, _legal(
        "宣言済みシールド能力を保持して実際のシールド移動を反映しました。509.5dのサバキZ確認へ進みます"
    )
