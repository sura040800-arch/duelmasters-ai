"""Card-independent deck-out evaluator for Comprehensive Rules Ver.1.55 104.2b.

The evaluator reads only a structurally valid, two-player GameState with one
explicitly owned deck zone per player. It issues a one-use GAME_OUTCOME receipt
only when exactly one opponent deck is empty. It does not mutate GameState.
"""
from __future__ import annotations

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from .evidence import (
    OFFICIAL_RULE_PDF,
    OFFICIAL_RULE_VERSION,
    EvidenceActionKind,
    EvidenceBinding,
    EvidenceIssuer,
    _make_verified_rule_evaluation,
)
from .status import DecisionStatus, RuleDecision

EVALUATOR_ID = "official.deck-out.104.2b"
RULE_CLAUSE = "104.2b"


def evaluate_deck_out(
    state: GameState, issuer: EvidenceIssuer
):
    """Return (one-use evidence, decision) for the 104.2b deck-out win.

    UNKNOWN is returned for malformed/ambiguous states, missing or duplicate
    deck zones, no empty deck, or simultaneous empty decks. The caller must
    invoke this immediately after each state transition that can change a deck
    zone, including intermediate effect steps, because 104.2b says the win is
    immediate even if the deck is empty only momentarily during an effect.
    """
    unknown = lambda reason: (
        None,
        RuleDecision(
            DecisionStatus.UNKNOWN,
            reason,
            f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION} {RULE_CLAUSE}",
        ),
    )
    # These objects cross the authorization boundary. Subclasses can override
    # validate_structure() or issue(), so accepting isinstance() here could let
    # caller-controlled behavior bypass the audited state/issuer implementations.
    if type(state) is not GameState or type(issuer) is not EvidenceIssuer:
        return unknown("GameStateまたはEvidenceIssuerが正規の型ではありません")
    # Nested frozen dataclasses are still subclassable. A ZoneState subclass
    # can override cards and spoof whether a deck is empty; reject non-canonical
    # nested state records before any rule-relevant observation.
    if (
        type(state.players) is not tuple
        or any(type(player) is not PlayerState for player in state.players)
        or type(state.zones) is not tuple
        or any(
            type(zone) is not ZoneState
            or type(zone.cards) is not tuple
            or any(type(card) is not CardInstance for card in zone.cards)
            for zone in state.zones
        )
    ):
        return unknown("GameState内のプレイヤー・ゾーン・物理カード記録が正規の型ではありません")

    # EvidenceBinding requires a non-negative exact int; bool is an int subclass
    # in Python, so reject it explicitly before constructing the binding.
    if type(state.revision) is not int or state.revision < 0:
        return unknown("GameState revision が0以上の整数ではありません")
    try:
        structure_errors = state.validate_structure()
    except Exception:
        return unknown("GameState構造検証中に例外が発生しました")
    if structure_errors:
        return unknown("GameState構造が未検証です")
    # GameState.validate_structure accepts str subclasses for game_id, while
    # EvidenceBinding requires an exact built-in str. Reject here so a
    # structurally accepted malformed ID cannot raise during receipt creation.
    if type(state.game_id) is not str or not state.game_id.strip():
        return unknown("game_idを正規の文字列として確認できません")
    if len(state.players) != 2:
        return unknown("104.2bの二人対戦としてプレイヤー数を確認できません")
    # GameState.validate_structure accepts string subclasses for some nested
    # identifiers. EvidenceBinding deliberately requires exact built-in str;
    # validate these values here so malformed-but-structurally-accepted states
    # resolve to UNKNOWN rather than raising while constructing the receipt.
    if any(
        type(player.player_id) is not str or not player.player_id.strip()
        for player in state.players
    ):
        return unknown("プレイヤーIDを正規の文字列として確認できません")

    player_ids = {player.player_id for player in state.players}
    deck_zones = [zone for zone in state.zones if zone.kind is ZoneKind.DECK]
    if any(
        type(zone.zone_id) is not str or not zone.zone_id.strip()
        or type(zone.owner_id) is not str or not zone.owner_id.strip()
        for zone in deck_zones
    ):
        return unknown("山札ゾーンIDまたは所有者IDを正規の文字列として確認できません")
    if len(deck_zones) != 2:
        return unknown("各プレイヤーに一つずつの山札ゾーンが必要です")
    by_owner = {}
    for zone in deck_zones:
        if zone.owner_id not in player_ids or zone.owner_id in by_owner:
            return unknown("山札ゾーンの所有者が不明または重複しています")
        by_owner[zone.owner_id] = zone
    if set(by_owner) != player_ids:
        return unknown("各プレイヤーの山札ゾーンを確認できません")

    empty_owners = [owner for owner, zone in by_owner.items() if len(zone.cards) == 0]
    if len(empty_owners) == 0:
        return unknown("104.2bの山札切れ勝利条件は成立していません")
    if len(empty_owners) != 1:
        return unknown("両プレイヤーの山札が空で勝者を一意に決定できません")

    loser_id = empty_owners[0]
    winner_id = next(
        player.player_id for player in state.players if player.player_id != loser_id
    )
    losing_deck = by_owner[loser_id]
    binding = EvidenceBinding(
        game_id=state.game_id,
        state_revision=state.revision,
        player_id=winner_id,
        card_instance_id=None,
        execution_id=f"deck-out:{state.revision}:{loser_id}",
        event_id=f"game-outcome:{state.revision}:{loser_id}",
        action_kind=EvidenceActionKind.GAME_OUTCOME,
        source_zone_id=losing_deck.zone_id,
        effective_face_id=None,
        rule_version=OFFICIAL_RULE_VERSION,
        rule_clauses=(RULE_CLAUSE,),
        official_source_url=OFFICIAL_RULE_PDF,
        game_loser_id=loser_id,
    )
    decision = RuleDecision(
        DecisionStatus.LEGAL,
        f"プレイヤー{winner_id}は104.2bにより即座に勝利します",
        f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION} {RULE_CLAUSE}",
    )
    evaluation = _make_verified_rule_evaluation(binding, decision, EVALUATOR_ID)
    if evaluation is None:
        return unknown("登録済み公式評価器による証明を生成できません")
    return issuer.issue(evaluation)

def evaluate_deck_out_after_transition(
    previous_state: GameState, current_state: GameState, issuer: EvidenceIssuer
):
    """Check Ver.1.55 104.2b immediately after one committed state transition.

    The caller must invoke this for every deck-changing transition, including
    each intermediate step of a resolving effect. A transition must preserve
    the stable game identity and advance the immutable state revision. The
    current state is then evaluated by the same closed 104.2b evaluator; this
    helper does not authorize or perform the transition itself.
    """
    unknown = lambda reason: (
        None,
        RuleDecision(
            DecisionStatus.UNKNOWN,
            reason,
            f"総合ゲームルール Ver.{OFFICIAL_RULE_VERSION} {RULE_CLAUSE}",
        ),
    )
    if type(previous_state) is not GameState or type(current_state) is not GameState:
        return unknown("遷移前後のGameStateが正規の型ではありません")
    if type(issuer) is not EvidenceIssuer:
        return unknown("EvidenceIssuerが正規の型ではありません")
    if (
        type(previous_state.game_id) is not str
        or not previous_state.game_id.strip()
        or type(current_state.game_id) is not str
        or not current_state.game_id.strip()
        or previous_state.game_id != current_state.game_id
    ):
        return unknown("遷移前後のgame_idが一致しません")
    if (
        type(previous_state.revision) is not int
        or previous_state.revision < 0
        or type(current_state.revision) is not int
        or current_state.revision != previous_state.revision + 1
    ):
        return unknown("遷移後のrevisionが遷移前より進んでいません")
    try:
        if previous_state.validate_structure():
            return unknown("遷移前GameStateの構造を確認できません")
    except Exception:
        return unknown("遷移前GameStateの構造検証中に例外が発生しました")
    return evaluate_deck_out(current_state, issuer)
