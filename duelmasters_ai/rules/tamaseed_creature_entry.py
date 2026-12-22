"""Entry-time creature classification for Tamaseed/Creatures.

Grounded narrowly in official Q&A 49939. The card's creature status is
snapshotted at the moment it enters the battle zone; later condition changes
do not retroactively change whether a creature entered.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision

SOURCE = "公式Q&A 49939"


@dataclass(frozen=True)
class TamaseedCreatureEntry:
    entry_event_id: str
    card_instance_id: str
    is_creature_at_entry: bool
    counts_as_creature_entering: bool

    def observe_later_creature_status(
        self, is_creature_now: bool, *, status_verified: bool
    ) -> tuple["TamaseedCreatureEntry", RuleDecision]:
        """Record a later observation without rewriting the entry-time event."""
        if type(status_verified) is not bool or type(is_creature_now) is not bool:
            return self, _unknown("後のカード特性の確認値が不正です")
        if not status_verified:
            return self, _unknown("現在のクリーチャー状態を確認できていません")
        return self, _legal(
            "後からクリーチャーになっても、出た時点の判定は変更しません"
        )


def record_tamaseed_creature_entry(
    *,
    entry_event_id: str,
    card_instance_id: str,
    card_type_verified: bool,
    is_tamaseed_creature: bool,
    creature_status_at_entry: bool,
    entry_status_verified: bool,
) -> tuple[TamaseedCreatureEntry | None, RuleDecision]:
    """Freeze whether this Tamaseed/Creature counted as a creature entering."""
    flags = (
        card_type_verified, is_tamaseed_creature,
        creature_status_at_entry, entry_status_verified,
    )
    if any(type(flag) is not bool for flag in flags):
        return None, _unknown("カード種類または出た時点の特性確認値が不正です")
    if not card_type_verified or not entry_status_verified:
        return None, _unknown("タマシード/クリーチャーの種類または出た時点の状態が未確認です")
    if not is_tamaseed_creature:
        return None, _unknown("この判定はタマシード/クリーチャー専用です")
    if any(not isinstance(value, str) or not value.strip()
           for value in (entry_event_id, card_instance_id)):
        return None, _unknown("出たイベントまたはカード個体を特定できません")

    record = TamaseedCreatureEntry(
        entry_event_id=entry_event_id,
        card_instance_id=card_instance_id,
        is_creature_at_entry=creature_status_at_entry,
        counts_as_creature_entering=creature_status_at_entry,
    )
    reason = (
        "出た時点でクリーチャーだったため、クリーチャーが出た扱いです"
        if creature_status_at_entry
        else "出た時点ではクリーチャーでないため、クリーチャーが出た扱いになりません"
    )
    return record, _legal(reason)


def _legal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
