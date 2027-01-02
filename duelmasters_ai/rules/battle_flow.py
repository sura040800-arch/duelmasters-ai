"""Battle sequencing from Comprehensive Game Rules Ver.1.55, 603.3, 115.2 and 701.13a-e.

This is a control-flow gate. It does not calculate modified power, detect abilities,
apply destruction replacements, or move cards between zones.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 603.3 / 115.2 / 701.13a-e"


class BattlePhase(str, Enum):
    BEFORE_BATTLE_TRIGGERS = "before_battle_triggers"
    POWER_COMPARISON = "power_comparison"
    LOSER_DESTRUCTION = "loser_destruction"
    RESULT_TRIGGERS = "result_triggers"
    BATTLE_END = "battle_end"
    AFTER_BATTLE_TRIGGERS = "after_battle_triggers"
    COMPLETE = "complete"


@dataclass(frozen=True, slots=True)
class TriggeredBattleAbility:
    """Observed pending trigger identity; not proof that its effect resolved."""
    ability_event_id: str
    controller_id: str


def order_battle_triggers(
    triggers: tuple[TriggeredBattleAbility, ...],
    *, turn_player_id: str, non_turn_player_id: str,
) -> tuple[tuple[TriggeredBattleAbility, ...] | None, RuleDecision]:
    """Order an already-detected trigger window, preserving each player's chosen order.

    Rule 603.3 requires the turn player's waiting effects to be processed first.
    This function only orders opaque event references; it neither discovers nor
    resolves abilities and cannot authorize a GameState mutation.
    """
    if (
        type(triggers) is not tuple
        or type(turn_player_id) is not str or not turn_player_id.strip()
        or type(non_turn_player_id) is not str or not non_turn_player_id.strip()
        or turn_player_id == non_turn_player_id
        or any(type(item) is not TriggeredBattleAbility for item in triggers)
        or any(
            type(item.ability_event_id) is not str or not item.ability_event_id.strip()
            or type(item.controller_id) is not str
            or item.controller_id not in (turn_player_id, non_turn_player_id)
            for item in triggers
        )
        or len({item.ability_event_id for item in triggers}) != len(triggers)
    ):
        return triggers if type(triggers) is tuple else None, _unknown(
            "誘発イベントの物理識別子・コントローラー・プレイヤー構成が不正です"
        )
    ordered = tuple(
        item for player_id in (turn_player_id, non_turn_player_id)
        for item in triggers if item.controller_id == player_id
    )
    return ordered, _legal("ターン・プレイヤーから順に誘発イベントを並べました（解決証拠ではありません）")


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
        if type(all_resolved) is not bool or all_resolved is not True:
            return self, _unknown("バトルする時の能力の解決完了を確認できていません")
        return BattleFlow(BattlePhase.POWER_COMPARISON, self.attacker_id, self.defender_id), _legal(
            "バトル前能力の解決完了を確認しました")

    def compare_power(
        self, attacker_id: str, defender_id: str, *,
        power_values_verified: bool, attacker_power: int, defender_power: int,
        battle_result_modifiers_checked: bool,
    ):
        if self.phase is not BattlePhase.POWER_COMPARISON:
            return self, _unknown("パワー比較の段階ではありません")
        if (
            type(power_values_verified) is not bool or power_values_verified is not True
            or type(battle_result_modifiers_checked) is not bool
            or battle_result_modifiers_checked is not True
        ):
            return self, _unknown("現在のパワーまたは勝敗変更効果を確認できていません")
        if (
            type(attacker_id) is not str or not attacker_id.strip()
            or type(defender_id) is not str or not defender_id.strip()
            or attacker_id == defender_id
            or type(attacker_power) is not int or type(defender_power) is not int
        ):
            return self, _unknown("バトル参加者または整数パワー値を確認できません")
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
        if (
            type(destruction_and_replacements_checked) is not bool
            or destruction_and_replacements_checked is not True
            or type(loser_destroyed_or_replacement_applied) is not bool
            or loser_destroyed_or_replacement_applied is not True
        ):
            return self, _unknown("敗者への破壊・置換処理の正式な完了を確認できていません")
        return BattleFlow(BattlePhase.RESULT_TRIGGERS, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, 0, 0), _legal(
            "敗者の破壊・置換処理を確認しました")

    def collect_result_triggers(self, *, detection_complete: bool, count: int):
        if self.phase is not BattlePhase.RESULT_TRIGGERS or self.result_trigger_count is None:
            return self, _unknown("バトル結果能力の収集段階ではありません")
        if self.result_trigger_count != 0 or self.result_triggers_resolved != 0:
            return self, _unknown("バトル結果能力の初回収集は既に完了しています")
        if (
            type(detection_complete) is not bool or detection_complete is not True
            or type(count) is not int or count < 0
        ):
            return self, _unknown("バトル結果能力の検出完了または待機数が不正です")
        phase = BattlePhase.BATTLE_END if count == 0 else BattlePhase.RESULT_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, count, 0), _legal(
            "バトル結果能力の待機数を記録しました")

    def resolve_result_trigger(self, *, resolution_confirmed: bool):
        if self.phase is not BattlePhase.RESULT_TRIGGERS or self.result_trigger_count is None:
            return self, _unknown("バトル結果能力の解決段階ではありません")
        if type(resolution_confirmed) is not bool or resolution_confirmed is not True:
            return self, _unknown("能力の解決完了を確認できていません")
        resolved = self.result_triggers_resolved + 1
        if resolved > self.result_trigger_count:
            return self, _unknown("待機能力数を超えています")
        phase = BattlePhase.BATTLE_END if resolved == self.result_trigger_count else BattlePhase.RESULT_TRIGGERS
        return BattleFlow(BattlePhase(phase), self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost, self.result_trigger_count,
                          resolved), _legal("バトル結果能力の解決を記録しました")

    def end_battle(self, *, battle_end_effects_checked: bool):
        if self.phase is not BattlePhase.BATTLE_END:
            return self, _unknown("バトル終了段階ではありません")
        if type(battle_end_effects_checked) is not bool or battle_end_effects_checked is not True:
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
        if (
            type(detection_complete) is not bool or detection_complete is not True
            or type(count) is not int or count < 0
        ):
            return self, _unknown("バトル後能力の検出完了または待機数が不正です")
        phase = BattlePhase.COMPLETE if count == 0 else BattlePhase.AFTER_BATTLE_TRIGGERS
        return BattleFlow(phase, self.attacker_id, self.defender_id,
                          self.winner_id, self.loser_id, self.both_lost,
                          self.result_trigger_count, self.result_triggers_resolved,
                          count, 0), _legal("バトル後能力の待機数を記録しました")

    def resolve_after_battle_trigger(self, *, resolution_confirmed: bool):
        if self.phase is not BattlePhase.AFTER_BATTLE_TRIGGERS or self.after_trigger_count is None:
            return self, _unknown("バトル後能力の解決段階ではありません")
        if type(resolution_confirmed) is not bool or resolution_confirmed is not True:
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
