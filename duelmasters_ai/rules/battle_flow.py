"""Battle sequencing from Comprehensive Game Rules Ver.1.55, 701.13a-e.

This is a non-authoritative sequencing adapter. Caller-supplied booleans and
power values are not trusted provenance and cannot authorize live-game legality
or prove that abilities, modifiers, destruction, or replacements were resolved.
A LEGAL result here means only that this local immutable flow accepted its
sequencing inputs. Production integration must additionally require the single
integration-owned, state/event-bound evidence issuer. This module does not
mutate GameState, calculate authoritative power, or move cards between zones.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 701.13a-e"


class BattleParticipantStatus(str, Enum):
    """Non-authoritative sequencing observation; never a live legality receipt."""
    PRESENT_IN_BATTLE_ZONE = "present_in_battle_zone"
    REMOVED_OR_EXCLUDED = "removed_or_excluded"
    UNKNOWN = "unknown"


class BattlePhase(str, Enum):
    BEFORE_BATTLE_TRIGGERS = "before_battle_triggers"
    CHECK_PARTICIPATION = "check_participation"
    BATTLE_NOT_PERFORMED = "battle_not_performed"
    POWER_COMPARISON = "power_comparison"
    LOSER_DESTRUCTION = "loser_destruction"
    RESULT_TRIGGERS = "result_triggers"
    BATTLE_END = "battle_end"
    AFTER_BATTLE_TRIGGERS = "after_battle_triggers"
    COMPLETE = "complete"


@dataclass(frozen=True)
class BattleFlow:
    phase: BattlePhase = BattlePhase.BEFORE_BATTLE_TRIGGERS
    attacker_id: str = ""
    defender_id: str = ""
    winner_id: str | None = None
    loser_id: str | None = None
    both_lost: bool = False
    result_trigger_count: int | None = None
    result_triggers_resolved: int = 0
    after_trigger_count: int | None = None
    after_triggers_resolved: int = 0

    def submit_before_battle_triggers(self, *, all_resolved: bool):
        if self.phase is not BattlePhase.BEFORE_BATTLE_TRIGGERS:
            return self, _unknown("バトル前能力を受け付ける段階ではありません")
        if (type(self.attacker_id) is not str or not self.attacker_id.strip()
                or type(self.defender_id) is not str or not self.defender_id.strip()
                or self.attacker_id == self.defender_id):
            return self, _unknown("バトル参加者2体の異なる物理カードIDを確認できていません")
        if type(all_resolved) is not bool or not all_resolved:
            return self, _unknown("バトルする時の能力解決完了を確認できていません")
        return BattleFlow(BattlePhase.CHECK_PARTICIPATION, self.attacker_id, self.defender_id), _legal(
            "バトル前能力の解決完了を記録しました。115.3aの参加継続確認へ進みます")

    def confirm_participants_remain(self, *, attacker_status: BattleParticipantStatus,
                                   defender_status: BattleParticipantStatus):
        """Sequence-only 115.3a checkpoint; statuses are not trusted live evidence.

        Production must derive these observations from the current GameState and
        event context. This adapter alone cannot authorize power comparison or
        any GameState mutation.
        """
        if self.phase is not BattlePhase.CHECK_PARTICIPATION:
            return self, _unknown("115.3aの戦闘参加継続を確認する段階ではありません")
        if (type(attacker_status) is not BattleParticipantStatus
                or type(defender_status) is not BattleParticipantStatus
                or attacker_status is BattleParticipantStatus.UNKNOWN
                or defender_status is BattleParticipantStatus.UNKNOWN):
            return self, _unknown("両参加者のバトルゾーン残留状態が不明です")
        if (attacker_status is BattleParticipantStatus.REMOVED_OR_EXCLUDED
                or defender_status is BattleParticipantStatus.REMOVED_OR_EXCLUDED):
            return BattleFlow(BattlePhase.BATTLE_NOT_PERFORMED,
                              self.attacker_id, self.defender_id), _legal(
                "115.3aにより両者のパワー比較を行わず、バトル不成立として終了します")
        return BattleFlow(BattlePhase.POWER_COMPARISON,
                          self.attacker_id, self.defender_id), _legal(
            "115.3aの順序チェック上、両参加者が残留しています。パワー比較段階へ進みます")

    def compare_power(
        self, attacker_id: str, defender_id: str, *,
        power_values_verified: bool, attacker_power: int, defender_power: int,
        battle_result_modifiers_checked: bool,
    ):
        if self.phase is not BattlePhase.POWER_COMPARISON:
            return self, _unknown("パワー比較の段階ではありません")
        if (type(power_values_verified) is not bool or not power_values_verified
            or type(battle_result_modifiers_checked) is not bool
            or not battle_result_modifiers_checked):
            return self, _unknown("現在のパワーまたは勝敗変更効果を確認できていません")
        if (not isinstance(attacker_id, str) or not attacker_id.strip()
            or not isinstance(defender_id, str) or not defender_id.strip()
            or attacker_id == defender_id
            or type(attacker_power) is not int or type(defender_power) is not int):
            return self, _unknown("バトルする2体を特定できません")
        if ((self.attacker_id and attacker_id != self.attacker_id)
            or (self.defender_id and defender_id != self.defender_id)):
            return self, _unknown("開始時に記録したバトル参加者と一致しません")
        if attacker_power > defender_power:
            winner, loser, both_lost = attacker_id, defender_id, False
        elif defender_power > attacker_power:
            winner, loser, both_lost = defender_id, attacker_id, False
        else:
            winner, loser, both_lost = None, None, True
        return BattleFlow(BattlePhase.LOSER_DESTRUCTION, attacker_id, defender_id,
                          winner, loser, both_lost), _legal("パワー比較結果を記録しました")

    def submit_loser_destruction(self, *, destruction_and_replacements_checked: bool,
                                 loser_destroyed_or_replacement_applied: bool):
        if self.phase is not BattlePhase.LOSER_DESTRUCTION:
            return self, _unknown("敗者の破壊処理を受け付ける段階ではありません")
        if (type(destruction_and_replacements_checked) is not bool
            or not destruction_and_replacements_checked):
            return self, _unknown("破壊および置換効果を確認できていません")
        if (type(loser_destroyed_or_replacement_applied) is not bool
            or not loser_destroyed_or_replacement_applied):
            return self, _unknown("敗者への破壊または置換処理の結果が不明です")
        return BattleFlow(BattlePhase.RESULT_TRIGGERS, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, 0, 0), _legal(
            "敗者の破壊・置換処理を確認しました")

    def collect_result_triggers(self, *, detection_complete: bool, count: int):
        if self.phase is not BattlePhase.RESULT_TRIGGERS or self.result_trigger_count is None:
            return self, _unknown("バトル結果能力の収集段階ではありません")
        if self.result_trigger_count != 0 or self.result_triggers_resolved != 0:
            return self, _unknown("バトル結果能力の初回収集は既に完了しています")
        if type(detection_complete) is not bool or not detection_complete or type(count) is not int or count < 0:
            return self, _unknown("バトル結果能力を完全に検出できていません")
        phase = BattlePhase.BATTLE_END if count == 0 else BattlePhase.RESULT_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, count, 0), _legal(
            "バトル結果能力の待機数を記録しました")

    def resolve_result_trigger(self, *, resolution_confirmed: bool):
        if self.phase is not BattlePhase.RESULT_TRIGGERS or self.result_trigger_count is None:
            return self, _unknown("バトル結果能力の解決段階ではありません")
        if type(resolution_confirmed) is not bool or not resolution_confirmed:
            return self, _unknown("能力の解決完了を確認できていません")
        resolved = self.result_triggers_resolved + 1
        if resolved > self.result_trigger_count:
            return self, _unknown("待機能力数を超えています")
        phase = BattlePhase.BATTLE_END if resolved == self.result_trigger_count else BattlePhase.RESULT_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, self.result_trigger_count,
                          resolved), _legal("バトル結果能力の解決を記録しました")

    def end_battle(self, *, battle_end_effects_checked: bool):
        if self.phase is not BattlePhase.BATTLE_END:
            return self, _unknown("バトル終了段階ではありません")
        if type(battle_end_effects_checked) is not bool or not battle_end_effects_checked:
            return self, _unknown("バトル中効果の終了を確認できていません")
        return BattleFlow(BattlePhase.AFTER_BATTLE_TRIGGERS, self.attacker_id,
                          self.defender_id, self.winner_id, self.loser_id, self.both_lost,
                          self.result_trigger_count, self.result_triggers_resolved,
                          0, 0), _legal("バトル終了を記録しました")

    def collect_after_battle_triggers(self, *, detection_complete: bool, count: int):
        if self.phase is not BattlePhase.AFTER_BATTLE_TRIGGERS or self.after_trigger_count is None:
            return self, _unknown("バトル後能力の収集段階ではありません")
        if self.after_trigger_count != 0 or self.after_triggers_resolved != 0:
            return self, _unknown("バトル後能力の初回収集は既に完了しています")
        if type(detection_complete) is not bool or not detection_complete or type(count) is not int or count < 0:
            return self, _unknown("バトル後能力を完全に検出できていません")
        phase = BattlePhase.COMPLETE if count == 0 else BattlePhase.AFTER_BATTLE_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost,
                          self.result_trigger_count, self.result_triggers_resolved,
                          count, 0), _legal("バトル後能力の待機数を記録しました")

    def resolve_after_battle_trigger(self, *, resolution_confirmed: bool):
        if self.phase is not BattlePhase.AFTER_BATTLE_TRIGGERS or self.after_trigger_count is None:
            return self, _unknown("バトル後能力の解決段階ではありません")
        if type(resolution_confirmed) is not bool or not resolution_confirmed:
            return self, _unknown("バトル後能力の解決完了を確認できていません")
        resolved = self.after_triggers_resolved + 1
        if resolved > self.after_trigger_count:
            return self, _unknown("待機能力数を超えています")
        phase = BattlePhase.COMPLETE if resolved == self.after_trigger_count else BattlePhase.AFTER_BATTLE_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost,
                          self.result_trigger_count, self.result_triggers_resolved,
                          self.after_trigger_count, resolved), _legal(
            "バトル後能力の解決を記録しました")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
