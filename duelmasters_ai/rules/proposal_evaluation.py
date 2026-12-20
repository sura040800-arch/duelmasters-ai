"""State-bound proposal evaluation with structural and catalog fail-closed gates.

This layer does not infer card text or implement game rules. It validates the
supplied snapshot and delegates the actual ruling to an explicitly registered
rule checker. Missing coverage remains UNKNOWN.
"""
from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState
from .registry import ActionProposal, RuleRegistry
from .status import RuleDecision, unsupported


def evaluate_proposal_for_state(
    game_state: GameState,
    catalog: CardCatalog,
    registry: RuleRegistry,
    proposal: ActionProposal,
) -> RuleDecision:
    """Evaluate one proposal only against a structurally valid, catalog-backed state."""
    if not isinstance(game_state, GameState):
        return unsupported("ゲーム状態の形式が不正です")
    if not isinstance(catalog, CardCatalog):
        return unsupported("カードカタログの形式が不正です")
    if not isinstance(registry, RuleRegistry):
        return unsupported("ルール登録器の形式が不正です")
    if not isinstance(proposal, ActionProposal):
        return unsupported("行動提案の形式が不正です")

    try:
        structural_errors = game_state.validate_structure()
        if structural_errors:
            return unsupported(
                "ゲーム状態の構造検査に失敗: " + "; ".join(structural_errors)
            )
        instances = tuple(
            card for zone in game_state.zones for card in zone.cards
        )
        catalog_errors = catalog.validate_instances(instances)
        if catalog_errors:
            return unsupported(
                "カードカタログとの整合性検査に失敗: "
                + "; ".join(catalog_errors)
            )
        if proposal.actor_id not in {
            player.player_id for player in game_state.players
        }:
            return unsupported("行動主体が現在のゲーム状態に存在しません")
        return registry.evaluate(game_state, proposal)
    except Exception:
        # Corrupt or malformed state data must never be treated as legal.
        return unsupported("状態・カード情報の検査中に例外が発生しました")


def evaluate_proposals_for_state(
    game_state: GameState,
    catalog: CardCatalog,
    registry: RuleRegistry,
    proposals: tuple[ActionProposal, ...] | list[ActionProposal],
) -> tuple[RuleDecision, ...]:
    """Evaluate a batch in input order; malformed batches fail closed as a whole.

    Each proposal still passes the same state/catalog gates and registered
    checker path. This is evaluation, not automatic legal-move generation.
    """
    if not isinstance(proposals, (tuple, list)) or not proposals:
        return (unsupported("行動提案一覧が空または不正です"),)
    if any(not isinstance(proposal, ActionProposal) for proposal in proposals):
        return (unsupported("行動提案一覧に不正な要素があります"),)
    return tuple(
        evaluate_proposal_for_state(game_state, catalog, registry, proposal)
        for proposal in proposals
    )
