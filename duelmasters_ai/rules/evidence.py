"""State-bound, one-use rule evidence shared by card-use and battle adapters.

This module is an integration boundary, not a rule evaluator. Only an
integration-owned adapter that has completed an authoritative, versioned
rules evaluation may call the private _make_verified_rule_evaluation factory.
Until such adapters exist, callers receive UNKNOWN and must not mutate state.

Python module privacy is an internal code-ownership boundary, not protection
against arbitrary code execution inside the process.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
import re
from threading import Lock
from types import MappingProxyType

from .status import DecisionStatus, RuleDecision

OFFICIAL_RULE_VERSION = "1.55"
OFFICIAL_RULE_PDF = "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf"
_RULE_PREFIX = f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION} "

_AUTHORITY_SEAL = object()


class EvidenceActionKind(str, Enum):
    CARD_EXECUTION = "card_execution"
    MANA_CHARGE = "mana_charge"
    MANA_PAYMENT = "mana_payment"
    ZONE_MOVE = "zone_move"
    ATTACK_DECLARATION = "attack_declaration"
    BATTLE_COMMIT = "battle_commit"
    SHIELD_MOVE = "shield_move"
    GAME_OUTCOME = "game_outcome"


class EvidenceParticipantRole(str, Enum):
    ATTACKER = "attacker"
    BLOCKER = "blocker"
    DEFENDER = "defender"


class EvidencePlacementOutcome(str, Enum):
    NO_REPLACEMENT = "no_replacement"
    REPLACEMENT_APPLIED = "replacement_applied"


class EvidenceManaChargeLimitSource(str, Enum):
    """Provenance for the resolved per-turn MANA_CHARGE limit (Ver.1.55 503.2)."""

    RULE_DEFAULT = "rule_default"
    CONTINUOUS_EFFECT = "continuous_effect"


class EvidenceBattleOutcome(str, Enum):
    """Outcome established by an audited battle evaluator (Ver.1.55 115.3a-d)."""

    ATTACKER_WINS = "attacker_wins"
    DEFENDER_WINS = "defender_wins"
    BOTH_WIN = "both_win"
    BOTH_LOSE = "both_lose"
    BATTLE_NOT_PERFORMED = "battle_not_performed"


class EvidenceTargetKind(str, Enum):
    PLAYER = "player"
    CARD_INSTANCE = "card_instance"


@dataclass(frozen=True, slots=True)
class EvidenceTarget:
    """Identity-only attack target binding; it does not prove target legality.

    Ver.1.55 506.1e permits a player or a tapped creature as the attack target.
    The audited evaluator must separately verify that a card target is a legal
    creature target at the relevant point in the live game state.
    """

    kind: EvidenceTargetKind
    player_id: str | None = None
    card_instance_id: str | None = None
    zone_id: str | None = None
    effective_face_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, EvidenceTargetKind):
            raise ValueError("attack target kind が不正です")
        if self.kind is EvidenceTargetKind.PLAYER:
            if (
                type(self.player_id) is not str or not self.player_id.strip()
                or self.card_instance_id is not None
                or self.zone_id is not None
                or self.effective_face_id is not None
            ):
                raise ValueError("PLAYER target は組み込みstr型のplayer_idのみを持つ必要があります")
        elif (
            self.player_id is not None
            or type(self.card_instance_id) is not str or not self.card_instance_id.strip()
            or type(self.zone_id) is not str or not self.zone_id.strip()
            or type(self.effective_face_id) is not str or not self.effective_face_id.strip()
        ):
            raise ValueError("CARD_INSTANCE target は組み込みstr型の物理カードID・ゾーン・実効面が必要です")


@dataclass(frozen=True, slots=True)
class EvidenceParticipant:
    """One physical combat participant, ordered by role in the battle receipt."""

    role: EvidenceParticipantRole
    player_id: str
    card_instance_id: str | None
    zone_id: str
    effective_face_id: str | None

    def __post_init__(self) -> None:
        if type(self.role) is not EvidenceParticipantRole:
            raise ValueError("participant role は EvidenceParticipantRole である必要があります")
        for name in ("player_id", "card_instance_id", "zone_id"):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise ValueError(f"participant {name} は空でない組み込みstr型である必要があります")
        if self.effective_face_id is not None and (
            type(self.effective_face_id) is not str or not self.effective_face_id.strip()
        ):
            raise ValueError("participant effective_face_id が不正です")


@dataclass(frozen=True, slots=True)
class EvidenceZoneMove:
    """One physical card's exact destination within an atomic zone-move batch.

    The parent EvidenceBinding supplies common game/revision/event context.
    This record binds the card-specific owner, source, destination, and
    replacement-effect identities; it does not evaluate those rules.
    """

    card_instance_id: str
    owner_id: str
    source_zone_id: str
    destination_zone_id: str
    applied_replacement_effect_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in ("card_instance_id", "owner_id", "source_zone_id", "destination_zone_id"):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise ValueError(f"shield move {name} は空でない組み込みstr型である必要があります")
        if self.source_zone_id == self.destination_zone_id:
            raise ValueError("shield move の移動元と移動先は異なる必要があります")
        effects = self.applied_replacement_effect_ids
        if (
            type(effects) is not tuple
            or any(type(x) is not str or not x.strip() for x in effects)
            or len(effects) != len(set(effects))
        ):
            raise ValueError("shield move の置換効果IDは重複のない文字列tupleが必要です")


@dataclass(frozen=True, slots=True)
class EvidencePaymentSource:
    """One physical mana card and the single civilization (if any) assigned to it.

    Ver.1.55 112.2a: a multi-civilization mana card can satisfy only one
    required civilization for a given payment; the evaluator must verify the
    assigned civilization against the card's authoritative live characteristics.
    """

    card_instance_id: str
    assigned_civilization: str | None

    def __post_init__(self) -> None:
        if type(self.card_instance_id) is not str or not self.card_instance_id.strip():
            raise ValueError("payment source card_instance_id は空でない文字列である必要があります")
        if self.assigned_civilization is not None and (
            type(self.assigned_civilization) is not str
            or self.assigned_civilization not in {"光", "水", "闇", "火", "自然"}
        ):
            raise ValueError("assigned_civilization は既知文明またはNoneである必要があります")


# Closed authorization registry. The only production evaluator currently
# registered is the card-independent deck-out condition in Ver.1.55 104.2b.
# Card execution, mana, attack, battle, and shield actions remain UNKNOWN until
# their own authoritative state/card evaluators are implemented.
_AUDITED_EVALUATOR_RULES = MappingProxyType({
    "official.deck-out.104.2b": MappingProxyType({
        EvidenceActionKind.GAME_OUTCOME: frozenset({"104.2b"}),
    }),
})

_RULE_CLAUSE_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])\d+(?:\.\d+)*[a-z]?(?![A-Za-z0-9])"
)


def _is_approved_evaluation(
    binding: EvidenceBinding, decision: RuleDecision, evaluator_id: str
) -> bool:
    """Validate the closed evaluator/action/clause contract at every boundary."""
    # Authorization must operate on the exact frozen contract types. A
    # subclass can override attribute access or validation and must not be
    # allowed to participate in receipt minting.
    if type(binding) is not EvidenceBinding or type(decision) is not RuleDecision:
        return False
    if type(evaluator_id) is not str or not evaluator_id:
        return False
    try:
        binding.__post_init__()
    except (AttributeError, TypeError, ValueError):
        return False
    allowed_actions = _AUDITED_EVALUATOR_RULES.get(evaluator_id)
    if not isinstance(allowed_actions, Mapping):
        return False
    allowed_clauses = allowed_actions.get(binding.action_kind)
    if not isinstance(allowed_clauses, frozenset):
        return False
    requested = set(binding.rule_clauses)
    if not requested or not requested.issubset(allowed_clauses):
        return False
    if decision.status is not DecisionStatus.LEGAL:
        return False
    reference = decision.rule_reference
    if not isinstance(reference, str) or not reference.startswith(_RULE_PREFIX):
        return False
    cited = set(_RULE_CLAUSE_TOKEN_RE.findall(reference))
    return requested.issubset(cited)


@dataclass(frozen=True, slots=True)
class EvidenceBinding:
    """Exact identity of the state transition a rule evaluation authorized."""

    game_id: str
    state_revision: int
    player_id: str
    card_instance_id: str
    execution_id: str
    event_id: str
    action_kind: EvidenceActionKind
    source_zone_id: str
    effective_face_id: str | None
    rule_version: str
    rule_clauses: tuple[str, ...]
    # GAME_OUTCOME binds the winner and the losing player's exact deck zone;
    # it is intentionally not tied to a physical card.
    game_loser_id: str | None = None
    # Distinct parent attack event for atomic battle/shield-break receipts.
    # event_id identifies this receipt's battle or shield-break event.
    parent_event_id: str | None = None
    # Attack target identity from Ver.1.55 506.1e; legality is evaluated separately.
    attack_target: EvidenceTarget | None = None
    official_source_url: str = OFFICIAL_RULE_PDF
    # Cost provenance is part of the same single-card execution receipt.
    effective_cost: int | None = None
    required_civilizations: tuple[str, ...] | None = None
    # MANA_PAYMENT binds the exact mana zone and each physical source card.
    payment_mana_zone_id: str | None = None
    payment_sources: tuple[EvidencePaymentSource, ...] = ()
    # Bind the authoritative definition identity for every physical-card action.
    card_definition_id: str | None = None
    # MANA_CHARGE binds the actual destination and resolved placement facts.
    destination_zone_id: str | None = None
    whole_card_civilizations: tuple[str, ...] | None = None
    placement_outcome: EvidencePlacementOutcome | None = None
    placement_effect_ids: tuple[str, ...] = ()
    # MANA_CHARGE binds the authoritative turn/step and resolved per-turn limit (Ver.1.55 500.1, 503.2).
    mana_turn_number: int | None = None
    mana_turn_player_id: str | None = None
    mana_turn_step: str | None = None
    mana_charges_used: int | None = None
    mana_charge_limit: int | None = None
    mana_charge_limit_source: EvidenceManaChargeLimitSource | None = None
    mana_charge_limit_effect_ids: tuple[str, ...] = ()
    applied_effect_ids: tuple[str, ...] = ()
    # Typed result is required for BATTLE_COMMIT; it is data from an audited evaluator,
    # never a caller-provided power comparison or legality flag.
    battle_outcome: EvidenceBattleOutcome | None = None
    # BATTLE_COMMIT binds every losing participant's actual disposition.
    # Moved losers carry exact source/destination/replacement identity; losers
    # that remain in place are listed separately (e.g. prevention effects).
    battle_moves: tuple[EvidenceZoneMove, ...] = ()
    battle_unmoved_loser_ids: tuple[str, ...] = ()
    # Multi-card bindings are reserved for atomic combat and shield transitions.
    participants: tuple[EvidenceParticipant, ...] = ()
    batch_id: str | None = None
    ordered_card_instance_ids: tuple[str, ...] = ()
    # Per-card source/destination and replacement identity for an atomic shield batch.
    shield_moves: tuple[EvidenceZoneMove, ...] = ()

    def __post_init__(self) -> None:
        if type(self.game_id) is not str or not self.game_id.strip():
            raise ValueError("game_id は空でない組み込みstr型である必要があります")
        if type(self.state_revision) is not int or self.state_revision < 0:
            raise ValueError("state_revision は0以上の整数である必要があります")
        for name in ("player_id", "execution_id", "event_id", "source_zone_id"):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise ValueError(f"{name} は空でない組み込みstr型である必要があります")
        if self.action_kind is EvidenceActionKind.GAME_OUTCOME:
            if self.card_instance_id is not None or self.card_definition_id is not None:
                raise ValueError("GAME_OUTCOME は物理カードID・カード定義IDに束縛できません")
            if (type(self.game_loser_id) is not str or not self.game_loser_id.strip()
                    or self.game_loser_id == self.player_id):
                raise ValueError("GAME_OUTCOME には勝者と異なる敗者IDが必要です")
            if self.effective_face_id is not None:
                raise ValueError("GAME_OUTCOME にカード面IDは指定できません")
        else:
            if type(self.card_instance_id) is not str or not self.card_instance_id.strip():
                raise ValueError("card_instance_id は空でない組み込みstr型である必要があります")
            if type(self.card_definition_id) is not str or not self.card_definition_id.strip():
                raise ValueError("card_definition_id は空でない組み込みstr型である必要があります")
            if self.game_loser_id is not None:
                raise ValueError("GAME_OUTCOME 以外に game_loser_id は指定できません")
        if not isinstance(self.action_kind, EvidenceActionKind):
            raise ValueError("action_kind は EvidenceActionKind である必要があります")
        if self.action_kind in {
            EvidenceActionKind.BATTLE_COMMIT,
            EvidenceActionKind.SHIELD_MOVE,
        }:
            if (
                not isinstance(self.parent_event_id, str)
                or not self.parent_event_id.strip()
                or self.parent_event_id == self.event_id
            ):
                raise ValueError("BATTLE_COMMIT/SHIELD_MOVE には event_id と異なる親攻撃 event_id が必要です")
        elif self.parent_event_id is not None:
            raise ValueError("攻撃に属さない操作に parent_event_id を指定できません")
        if self.action_kind is EvidenceActionKind.ATTACK_DECLARATION:
            if type(self.attack_target) is not EvidenceTarget:
                raise ValueError("ATTACK_DECLARATION には正規の型付き攻撃先IDが必要です")
            try:
                EvidenceTarget.__post_init__(self.attack_target)
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError("attack_target の内部構造が不正です") from exc
        elif self.attack_target is not None:
            raise ValueError("攻撃宣言以外の操作に attack_target を指定できません")
        if self.effective_face_id is not None and (
            type(self.effective_face_id) is not str or not self.effective_face_id.strip()
        ):
            raise ValueError("effective_face_id が不正です")
        if self.rule_version != OFFICIAL_RULE_VERSION:
            raise ValueError("未承認の総合ゲームルール版です")
        if (
            not isinstance(self.rule_clauses, tuple)
            or not self.rule_clauses
            or any(not isinstance(x, str) or not x.strip() for x in self.rule_clauses)
        ):
            raise ValueError("rule_clauses は空でない文字列tupleである必要があります")
        if (
            not isinstance(self.official_source_url, str)
            or self.official_source_url != OFFICIAL_RULE_PDF
        ):
            raise ValueError("承認済み公式総合ルールPDFの完全一致URLが必要です")
        if self.effective_cost is not None and (
            type(self.effective_cost) is not int or self.effective_cost < 0
        ):
            raise ValueError("effective_cost は0以上の整数またはNoneである必要があります")
        if self.required_civilizations is not None:
            valid_civilizations = {"光", "水", "闇", "火", "自然"}
            if (
                not isinstance(self.required_civilizations, tuple)
                or any(not isinstance(c, str) or c not in valid_civilizations
                       for c in self.required_civilizations)
                or len(self.required_civilizations) != len(set(self.required_civilizations))
            ):
                raise ValueError("required_civilizations は重複のない既知文明tupleである必要があります")
        if self.action_kind is EvidenceActionKind.MANA_CHARGE:
            # A charge receipt must bind the exact effective face observed in
            # the live state. Whole-card civilization data alone cannot
            # identify which face/printing the physical card represented.
            if not isinstance(self.effective_face_id, str) or not self.effective_face_id.strip():
                raise ValueError("MANA_CHARGE には信頼できる実効カード面IDが必要です")
            if (
                not isinstance(self.destination_zone_id, str)
                or not self.destination_zone_id.strip()
                or self.destination_zone_id == self.source_zone_id
            ):
                raise ValueError("MANA_CHARGE にはsourceと異なるdestination zoneが必要です")
            valid_civilizations = {"光", "水", "闇", "火", "自然"}
            if (
                not isinstance(self.whole_card_civilizations, tuple)
                or any(not isinstance(c, str) or c not in valid_civilizations
                       for c in self.whole_card_civilizations)
                or len(self.whole_card_civilizations)
                   != len(set(self.whole_card_civilizations))
            ):
                raise ValueError("MANA_CHARGE には重複のないカード全体の文明tupleが必要です")
            if (
                type(self.mana_turn_number) is not int or self.mana_turn_number < 1
                or type(self.mana_turn_player_id) is not str
                or self.mana_turn_player_id != self.player_id
                or type(self.mana_turn_step) is not str
                or self.mana_turn_step != "mana_charge"
                or type(self.mana_charges_used) is not int or self.mana_charges_used < 0
                or type(self.mana_charge_limit) is not int or self.mana_charge_limit < 0
                or self.mana_charges_used >= self.mana_charge_limit
            ):
                raise ValueError("MANA_CHARGE には一致するターンカーソルと解決済みチャージ上限が必要です")
            if type(self.mana_charge_limit_source) is not EvidenceManaChargeLimitSource:
                raise ValueError("MANA_CHARGE にはチャージ上限の信頼できる根拠種別が必要です")
            if (
                type(self.mana_charge_limit_effect_ids) is not tuple
                or any(type(x) is not str or not x.strip()
                       for x in self.mana_charge_limit_effect_ids)
                or len(self.mana_charge_limit_effect_ids)
                   != len(set(self.mana_charge_limit_effect_ids))
            ):
                raise ValueError("mana_charge_limit_effect_ids は重複のないID tupleが必要です")
            if (
                self.mana_charge_limit_source is EvidenceManaChargeLimitSource.RULE_DEFAULT
                and (self.mana_charge_limit != 1 or self.mana_charge_limit_effect_ids)
            ) or (
                self.mana_charge_limit_source is EvidenceManaChargeLimitSource.CONTINUOUS_EFFECT
                and not self.mana_charge_limit_effect_ids
            ):
                raise ValueError("チャージ上限の値と公式ルール/継続的効果の根拠が一致しません")
            if not isinstance(self.placement_outcome, EvidencePlacementOutcome):
                raise ValueError("MANA_CHARGE には型付きplacement outcomeが必要です")
            if (
                not isinstance(self.placement_effect_ids, tuple)
                or any(not isinstance(x, str) or not x.strip()
                       for x in self.placement_effect_ids)
                or len(self.placement_effect_ids) != len(set(self.placement_effect_ids))
            ):
                raise ValueError("placement_effect_ids は重複のないeffect ID tupleが必要です")
            if (
                self.placement_outcome is EvidencePlacementOutcome.NO_REPLACEMENT
                and self.placement_effect_ids
            ) or (
                self.placement_outcome is EvidencePlacementOutcome.REPLACEMENT_APPLIED
                and not self.placement_effect_ids
            ):
                raise ValueError("placement outcomeと適用済み置換効果IDが一致しません")
        elif any(value is not None for value in (
            self.mana_turn_number, self.mana_turn_player_id, self.mana_turn_step,
            self.mana_charges_used, self.mana_charge_limit, self.mana_charge_limit_source,
        )) or self.mana_charge_limit_effect_ids != ():
            raise ValueError("MANA_CHARGE以外の証明にターン/チャージ情報を指定できません")
        elif (
            self.destination_zone_id is not None
            or self.whole_card_civilizations is not None
            or self.placement_outcome is not None
            or self.placement_effect_ids != ()
        ):
            raise ValueError("MANA_CHARGE以外の証明にチャージ配置情報を指定できません")
        if self.action_kind is EvidenceActionKind.MANA_PAYMENT:
            if not isinstance(self.payment_mana_zone_id, str) or not self.payment_mana_zone_id.strip():
                raise ValueError("MANA_PAYMENT には空でない payment_mana_zone_id が必要です")
            if not isinstance(self.payment_sources, tuple) or any(
                type(source) is not EvidencePaymentSource for source in self.payment_sources
            ):
                raise ValueError("payment_sources は正規の EvidencePaymentSource tuple である必要があります")
            for source in self.payment_sources:
                try:
                    EvidencePaymentSource.__post_init__(source)
                except (AttributeError, TypeError, ValueError) as exc:
                    raise ValueError("payment source の内部構造が不正です") from exc
            source_ids = tuple(source.card_instance_id for source in self.payment_sources)
            if len(source_ids) != len(set(source_ids)):
                raise ValueError("同じ物理マナカードを複数回支払いに使用できません")
            assigned = tuple(
                source.assigned_civilization
                for source in self.payment_sources
                if source.assigned_civilization is not None
            )
            required = self.required_civilizations or ()
            if len(assigned) != len(set(assigned)) or set(assigned) != set(required):
                raise ValueError("必要文明はそれぞれ別の物理カード1枚に割り当てる必要があります")
            if self.effective_cost and not self.payment_sources:
                raise ValueError("正の実効コストに支払い元カードがありません")
        elif self.payment_mana_zone_id is not None or self.payment_sources != ():
            raise ValueError("MANA_PAYMENT 以外の証明にマナ支払い元を指定できません")
        if (
            not isinstance(self.applied_effect_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in self.applied_effect_ids)
            or len(self.applied_effect_ids) != len(set(self.applied_effect_ids))
        ):
            raise ValueError("applied_effect_ids は重複のない空でないIDのtupleである必要があります")
        if (
            not isinstance(self.participants, tuple)
            or any(type(p) is not EvidenceParticipant for p in self.participants)
        ):
            raise ValueError("participants は正規の EvidenceParticipant のtupleである必要があります")
        for participant in self.participants:
            try:
                EvidenceParticipant.__post_init__(participant)
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError("participant の内部構造が不正です") from exc
        if self.action_kind is EvidenceActionKind.BATTLE_COMMIT:
            if not isinstance(self.battle_outcome, EvidenceBattleOutcome):
                raise ValueError("BATTLE_COMMIT には監査済み評価から得た型付き結果が必要です")
            roles = tuple(p.role for p in self.participants)
            participant_ids = tuple(p.card_instance_id for p in self.participants)
            if (
                roles not in (
                    (EvidenceParticipantRole.ATTACKER, EvidenceParticipantRole.BLOCKER),
                    (EvidenceParticipantRole.ATTACKER, EvidenceParticipantRole.DEFENDER),
                )
                or len(set(participant_ids)) != 2
                or self.participants[0].player_id != self.player_id
                or self.participants[1].player_id == self.player_id
                or any(p.effective_face_id is None for p in self.participants)
                or self.participants[0].card_instance_id != self.card_instance_id
                or self.participants[0].zone_id != self.source_zone_id
                or self.batch_id is not None
                or self.ordered_card_instance_ids != ()
                or self.shield_moves != ()
            ):
                raise ValueError("BATTLE_COMMIT には攻撃者とブロッカーまたは攻撃対象クリーチャーの順序付き2参加者が必要です")
            if (
                not isinstance(self.battle_moves, tuple)
                or any(type(move) is not EvidenceZoneMove for move in self.battle_moves)
                or not isinstance(self.battle_unmoved_loser_ids, tuple)
                or any(not isinstance(card_id, str) or not card_id.strip()
                       for card_id in self.battle_unmoved_loser_ids)
                or len(self.battle_unmoved_loser_ids) != len(set(self.battle_unmoved_loser_ids))
            ):
                raise ValueError("BATTLE_COMMIT の敗者処理情報が不正です")
            for move in self.battle_moves:
                try:
                    EvidenceZoneMove.__post_init__(move)
                except (AttributeError, TypeError, ValueError) as exc:
                    raise ValueError("battle move の内部構造が不正です") from exc
            moved_ids = tuple(move.card_instance_id for move in self.battle_moves)
            if len(moved_ids) != len(set(moved_ids)):
                raise ValueError("BATTLE_COMMIT の移動カードIDが重複しています")
            expected_losers = {
                EvidenceBattleOutcome.ATTACKER_WINS: {participant_ids[1]},
                EvidenceBattleOutcome.DEFENDER_WINS: {participant_ids[0]},
                EvidenceBattleOutcome.BOTH_LOSE: set(participant_ids),
                EvidenceBattleOutcome.BOTH_WIN: set(),
                EvidenceBattleOutcome.BATTLE_NOT_PERFORMED: set(),
            }[self.battle_outcome]
            moved_set = set(moved_ids)
            unmoved_set = set(self.battle_unmoved_loser_ids)
            if (
                moved_set.intersection(unmoved_set)
                or moved_set.union(unmoved_set) != expected_losers
            ):
                raise ValueError("BATTLE_COMMIT は勝敗結果に対応する全敗者を移動または不移動として一意に束縛する必要があります")
            participant_by_id = {p.card_instance_id: p for p in self.participants}
            if any(
                move.owner_id != participant_by_id[move.card_instance_id].player_id
                or move.source_zone_id != participant_by_id[move.card_instance_id].zone_id
                for move in self.battle_moves
            ):
                raise ValueError("BATTLE_COMMIT の各敗者移動は参加者の所有者・移動元ゾーンと一致する必要があります")
        elif self.action_kind is EvidenceActionKind.SHIELD_MOVE:
            if self.battle_outcome is not None:
                raise ValueError("SHIELD_MOVE にバトル結果を指定できません")
            ids = self.ordered_card_instance_ids
            moves = self.shield_moves
            if (
                self.participants != ()
                or not isinstance(self.batch_id, str) or not self.batch_id.strip()
                or not isinstance(ids, tuple) or not ids
                or any(not isinstance(x, str) or not x.strip() for x in ids)
                or len(ids) != len(set(ids))
                or ids[0] != self.card_instance_id
                or not isinstance(moves, tuple)
                or any(type(move) is not EvidenceZoneMove for move in moves)
            ):
                raise ValueError("SHIELD_MOVE には一意な順序付き盾カードID・移動情報・batch_idが必要です")
            for move in moves:
                try:
                    EvidenceZoneMove.__post_init__(move)
                except (AttributeError, TypeError, ValueError) as exc:
                    raise ValueError("shield move の内部構造が不正です") from exc
            if (
                tuple(move.card_instance_id for move in moves) != ids
                or any(move.owner_id != self.player_id or move.source_zone_id != self.source_zone_id
                       for move in moves)
            ):
                raise ValueError("SHIELD_MOVE の各カード移動は順序・所有者・共通移動元と完全一致する必要があります")
        elif (
            self.participants != () or self.batch_id is not None
            or self.ordered_card_instance_ids != () or self.shield_moves != ()
            or self.battle_outcome is not None or self.battle_moves != ()
            or self.battle_unmoved_loser_ids != ()
        ):
            raise ValueError("単一カード操作に戦闘参加者・バトル結果または盾バッチを指定できません")
        if self.action_kind in {
            EvidenceActionKind.CARD_EXECUTION,
            EvidenceActionKind.MANA_PAYMENT,
        } and (
            self.effective_cost is None or self.required_civilizations is None
        ):
            raise ValueError("カード実行・マナ支払い証明には実効コストと必要文明が必要です")


@dataclass(frozen=True, slots=True, init=False)
class _VerifiedRuleEvaluation:
    binding: EvidenceBinding
    decision: RuleDecision
    evaluator_id: str
    _seal: object = field(repr=False, compare=False)

    def __init__(self, binding: EvidenceBinding, decision: RuleDecision,
                 evaluator_id: str, *, _seal: object = None) -> None:
        if _seal is not _AUTHORITY_SEAL:
            raise TypeError("VerifiedRuleEvaluation は信頼済みルールアダプターのみ生成できます")
        object.__setattr__(self, "binding", binding)
        object.__setattr__(self, "decision", decision)
        object.__setattr__(self, "evaluator_id", evaluator_id)
        object.__setattr__(self, "_seal", _seal)


@dataclass(frozen=True, slots=True, init=False)
class RuleEvidence:
    """Opaque receipt; identity is checked against the issuing issuer's ledger."""

    binding: EvidenceBinding
    issuer_id: int
    nonce: int
    evaluator_id: str
    _seal: object = field(repr=False, compare=False)

    def __init__(self, binding: EvidenceBinding, issuer_id: int, nonce: int,
                 evaluator_id: str, *, _seal: object = None) -> None:
        if _seal is not _AUTHORITY_SEAL:
            raise TypeError("RuleEvidence は EvidenceIssuer のみ生成できます")
        object.__setattr__(self, "binding", binding)
        object.__setattr__(self, "issuer_id", issuer_id)
        object.__setattr__(self, "nonce", nonce)
        object.__setattr__(self, "evaluator_id", evaluator_id)
        object.__setattr__(self, "_seal", _seal)


def _make_verified_rule_evaluation(
    binding: EvidenceBinding, decision: RuleDecision, evaluator_id: str
) -> _VerifiedRuleEvaluation | None:
    """Private factory reserved for explicitly registered rule adapters."""
    if not _is_approved_evaluation(binding, decision, evaluator_id):
        return None
    return _VerifiedRuleEvaluation(
        binding, decision, evaluator_id, _seal=_AUTHORITY_SEAL
    )

class EvidenceIssuer:
    """Single shared issuer/consumer ledger injected into action subsystems.

    issue() accepts only a sealed evaluation produced by an audited adapter;
    caller booleans, plain RuleDecision values, and card catalog data cannot
    mint evidence. consume() is exact-binding and one-use.
    """

    def __init__(self) -> None:
        self._issuer_id = id(self)
        self._next_nonce = 1
        self._issued: dict[int, RuleEvidence] = {}
        self._issued_bindings: set[EvidenceBinding] = set()
        self._consumed: set[int] = set()
        self._lock = Lock()

    def issue(
        self, evaluation: _VerifiedRuleEvaluation | None
    ) -> tuple[RuleEvidence | None, RuleDecision]:
        if (
            type(evaluation) is not _VerifiedRuleEvaluation
            or getattr(evaluation, "_seal", None) is not _AUTHORITY_SEAL
            or type(getattr(evaluation, "decision", None)) is not RuleDecision
            or evaluation.decision.status is not DecisionStatus.LEGAL
            or type(getattr(evaluation, "binding", None)) is not EvidenceBinding
            or type(getattr(evaluation, "evaluator_id", None)) is not str
            or not _is_approved_evaluation(
                evaluation.binding, evaluation.decision, evaluation.evaluator_id
            )
        ):
            return None, RuleDecision(
                DecisionStatus.UNKNOWN,
                "信頼済み公式ルール評価がありません。状態変更を許可しません",
                f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION}",
            )
        with self._lock:
            if evaluation.binding in self._issued_bindings:
                return None, RuleDecision(
                    DecisionStatus.UNKNOWN,
                    "同一の状態・実行・イベントバインディングには証拠を再発行できません",
                    f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION}",
                )
            self._issued_bindings.add(evaluation.binding)
            nonce = self._next_nonce
            self._next_nonce += 1
            receipt = RuleEvidence(
                evaluation.binding, self._issuer_id, nonce, evaluation.evaluator_id,
                _seal=_AUTHORITY_SEAL,
            )
            self._issued[nonce] = receipt
            return receipt, evaluation.decision

    def consume(
        self, evidence: RuleEvidence | None, expected: EvidenceBinding
    ) -> RuleDecision:
        if type(expected) is not EvidenceBinding:
            return self._unknown("期待する状態・実行バインディングが不正です")
        with self._lock:
            if (
                type(evidence) is not RuleEvidence
                or getattr(evidence, "_seal", None) is not _AUTHORITY_SEAL
                or getattr(evidence, "issuer_id", None) != self._issuer_id
                or type(getattr(evidence, "nonce", None)) is not int
                or self._issued.get(evidence.nonce) is not evidence
                or type(getattr(evidence, "binding", None)) is not EvidenceBinding
            ):
                return self._unknown("発行元が不明、偽造、または別の発行器の証拠です")
            if evidence.nonce in self._consumed:
                return self._unknown("証拠は既に使用済みです")
            if evidence.binding != expected:
                return self._unknown("Game ID・Revision・プレイヤー・物理カード・実行・イベント等が一致しません")
            self._consumed.add(evidence.nonce)
            return RuleDecision(
                DecisionStatus.LEGAL,
                "一致する状態バインディングの証拠を一度だけ消費しました",
                evidence.binding.official_source_url + " / " + ", ".join(evidence.binding.rule_clauses),
            )

    @staticmethod
    def _unknown(reason: str) -> RuleDecision:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            reason,
            f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION}",
        )


@dataclass(frozen=True, slots=True)
class ManaChargeTurnContext:
    """Trusted turn-only facts extracted from a structurally valid live GameState.

    This context is not a rules decision and cannot issue evidence. Card
    identity, hand ownership, official characteristics, replacement effects,
    and the actual hand-to-mana event must be evaluated independently.
    """

    game_id: str
    state_revision: int
    player_id: str
    turn_number: int
    turn_step: str
    mana_charges_used: int
    mana_charge_limit: int

    def __post_init__(self) -> None:
        # This context is not an authorization receipt, but its public value
        # object must still reject malformed or forged turn facts.
        if type(self.game_id) is not str or not self.game_id.strip():
            raise ValueError("mana turn context game_id が不正です")
        if type(self.state_revision) is not int or self.state_revision < 0:
            raise ValueError("mana turn context revision が不正です")
        if type(self.player_id) is not str or not self.player_id.strip():
            raise ValueError("mana turn context player_id が不正です")
        if type(self.turn_number) is not int or self.turn_number < 1:
            raise ValueError("mana turn context turn_number が不正です")
        if type(self.turn_step) is not str or self.turn_step != "mana_charge":
            raise ValueError("mana turn context step が不正です")
        if type(self.mana_charges_used) is not int or self.mana_charges_used < 0:
            raise ValueError("mana turn context charge count が不正です")
        if type(self.mana_charge_limit) is not int or self.mana_charge_limit < 0:
            raise ValueError("mana turn context charge limit が不正です")
        if self.mana_charges_used >= self.mana_charge_limit:
            raise ValueError("mana turn context charge limit is exhausted")


def resolve_trusted_mana_charge_turn_context(
    state: object, acting_player_id: object
) -> ManaChargeTurnContext | None:
    """Extract only the trusted turn window required by Ver.1.55 500.1/503.2.

    Returns None for malformed state, wrong player/step, or an unresolved
    charge limit. This helper is context extraction only, never authorization.
    """
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor, TurnStep

    if type(state) is not GameState:
        return None
    if type(acting_player_id) is not str or not acting_player_id.strip():
        return None
    try:
        # Revision is part of every evidence binding. GameState structural
        # validation does not itself establish this evidence-specific invariant.
        if type(state.revision) is not int or state.revision < 0:
            return None
        if state.validate_structure():
            return None
        cursor = state.turn_cursor
        used = state.mana_charges_used
        limit = state.mana_charge_limit
        if (
            type(cursor) is not TurnCursor
            or type(cursor.turn_number) is not int
            or cursor.turn_number < 1
            or type(cursor.active_player_id) is not str
            or not cursor.active_player_id.strip()
            or type(cursor.step) is not TurnStep
            or cursor.step is not TurnStep.MANA_CHARGE
            or type(state.game_id) is not str
            or not state.game_id.strip()
            or type(state.active_player_id) is not str
            or state.active_player_id != acting_player_id
            or cursor.active_player_id != acting_player_id
            or type(used) is not int
            or type(limit) is not int
            or used < 0
            or limit < 0
            or used >= limit
        ):
            return None
        return ManaChargeTurnContext(
            game_id=state.game_id,
            state_revision=state.revision,
            player_id=acting_player_id,
            turn_number=cursor.turn_number,
            turn_step=cursor.step.value,
            mana_charges_used=used,
            mana_charge_limit=limit,
        )
    except Exception:
        # Structural validation is an external trust boundary. Any unexpected
        # validator failure must leave the charge context unresolved.
        return None
