import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from unittest.mock import patch

from duelmasters_ai.rules.evidence import (
    OFFICIAL_RULE_PDF,
    EvidenceActionKind,
    EvidenceBinding,
    EvidenceBattleOutcome,
    EvidenceIssuer,
    EvidenceParticipant,
    EvidenceParticipantRole,
    EvidencePaymentSource,
    EvidencePlacementOutcome,
    EvidenceManaChargeLimitSource,
    EvidenceTarget,
    EvidenceTargetKind,
    EvidenceZoneMove,
    ManaChargeTurnContext,
    resolve_trusted_mana_charge_turn_context,
    RuleEvidence,
    _AUDITED_EVALUATOR_RULES,
    _VerifiedRuleEvaluation,
    _make_verified_rule_evaluation,
)
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision
from duelmasters_ai.game.state import GameState, PlayerState
from duelmasters_ai.game.turn import TurnCursor, TurnStep


def binding():
    return EvidenceBinding(
        game_id="game-2026-12-28-1",
        state_revision=12,
        player_id="p1",
        card_instance_id="physical-card-7",
        card_definition_id="definition-7",
        execution_id="execution-3",
        event_id="event-9",
        action_kind=EvidenceActionKind.CARD_EXECUTION,
        source_zone_id="p1-hand",
        effective_face_id="face-a",
        rule_version="1.55",
        rule_clauses=("601.1a", "601.1g"),
        official_source_url=OFFICIAL_RULE_PDF,
        effective_cost=2,
        required_civilizations=("闇",),
        applied_effect_ids=("cost-reduction-1",),
    )


def payment_binding():
    return replace(
        binding(),
        action_kind=EvidenceActionKind.MANA_PAYMENT,
        rule_clauses=(
            "105.3", "105.4a", "107.2",
            "112.2a", "112.2b", "112.2c",
            "601.1a", "601.1g",
        ),
        required_civilizations=("光", "水"),
        payment_mana_zone_id="p1-mana",
        payment_sources=(
            EvidencePaymentSource("mana-light", "光"),
            EvidencePaymentSource("mana-water", "水"),
            EvidencePaymentSource("mana-generic", None),
        ),
    )


def mana_charge_binding():
    return replace(
        binding(),
        action_kind=EvidenceActionKind.MANA_CHARGE,
        source_zone_id="p1-hand",
        rule_clauses=(
            "106.2a", "106.2b", "106.2c", "106.4",
            "405.1", "503.1", "503.2", "609.1", "609.1a",
            "609.2", "609.3", "609.4", "701.8a",
        ),
        destination_zone_id="p1-mana",
        whole_card_civilizations=("火", "闇"),
        placement_outcome=EvidencePlacementOutcome.NO_REPLACEMENT,
        placement_effect_ids=(),
        mana_turn_number=4,
        mana_turn_player_id="p1",
        mana_turn_step="mana_charge",
        mana_charges_used=0,
        mana_charge_limit=1,
        mana_charge_limit_source=EvidenceManaChargeLimitSource.RULE_DEFAULT,
        mana_charge_limit_effect_ids=(),
    )


def verified_evaluation(value=None):
    current = value or binding()
    decision = RuleDecision(
        DecisionStatus.LEGAL,
        "テスト用の信頼済み評価",
        "総合ゲームルール Ver.1.55 " + " ".join(current.rule_clauses),
    )
    return _make_verified_rule_evaluation(current, decision, "test-only.evidence-ledger")




def _test_evaluator():
    """Temporarily register a test-only adapter; never available in production."""
    return patch(
        "duelmasters_ai.rules.evidence._AUDITED_EVALUATOR_RULES",
        {
            "test-only.evidence-ledger": {
                EvidenceActionKind.CARD_EXECUTION: frozenset({
                    "601.1a", "601.1b", "601.1c", "601.1d",
                    "601.1e", "601.1f", "601.1g",
                }),
                EvidenceActionKind.MANA_CHARGE: frozenset({
                    "106.2a", "106.2b", "106.2c", "106.4",
                    "405.1", "503.1", "503.2", "609.1", "609.1a",
                    "609.2", "609.3", "609.4", "701.8a",
                }),
                EvidenceActionKind.MANA_PAYMENT: frozenset({
                    "105.3", "105.4a", "107.2",
                    "112.2a", "112.2b", "112.2c",
                    "601.1a", "601.1g",
                }),
                EvidenceActionKind.ATTACK_DECLARATION: frozenset({
                    "506.1a", "506.1b", "506.1c", "506.1d", "506.1e",
                    "506.3a", "506.3b", "506.3c", "506.3d", "506.3e",
                }),
                EvidenceActionKind.BATTLE_COMMIT: frozenset({
                    "115.2", "115.3a", "115.3b", "115.3c", "115.3d",
                }),
                EvidenceActionKind.SHIELD_MOVE: frozenset({
                    "509.2", "509.5", "509.5c", "509.5d", "509.5e",
                    "509.6", "603.7", "603.7a", "603.7b",
                }),
            }
        },
    )

def battle_binding(outcome=EvidenceBattleOutcome.ATTACKER_WINS):
    attacker = EvidenceParticipant(
        EvidenceParticipantRole.ATTACKER, "p1", "physical-card-7", "battle-zone-p1", "face-a"
    )
    blocker = EvidenceParticipant(
        EvidenceParticipantRole.BLOCKER, "p2", "physical-card-8", "battle-zone-p2", "face-b"
    )
    losers = {
        EvidenceBattleOutcome.ATTACKER_WINS: (blocker,),
        EvidenceBattleOutcome.DEFENDER_WINS: (attacker,),
        EvidenceBattleOutcome.BOTH_LOSE: (attacker, blocker),
        EvidenceBattleOutcome.BOTH_WIN: (),
        EvidenceBattleOutcome.BATTLE_NOT_PERFORMED: (),
    }[outcome]
    moves = tuple(
        EvidenceZoneMove(p.card_instance_id, p.player_id, p.zone_id,
                         f"{p.player_id}-graveyard")
        for p in losers
    )
    return replace(
        binding(),
        event_id="battle-event-5",
        action_kind=EvidenceActionKind.BATTLE_COMMIT,
        source_zone_id="battle-zone-p1",
        rule_clauses=("115.2", "115.3a", "115.3b", "115.3c", "115.3d"),
        parent_event_id="attack-event-3",
        participants=(attacker, blocker),
        battle_outcome=outcome,
        battle_moves=moves,
        battle_unmoved_loser_ids=(),
    )


def shield_binding():
    return replace(
        binding(),
        player_id="p2",
        card_instance_id="shield-1",
        source_zone_id="p2-shields",
        event_id="shield-break-event-4",
        action_kind=EvidenceActionKind.SHIELD_MOVE,
        rule_clauses=(
            "509.2", "509.5", "509.5c", "509.5d", "509.5e",
            "509.6", "603.7", "603.7a", "603.7b",
        ),
        parent_event_id="attack-event-3",
        batch_id="shield-break-event-4",
        ordered_card_instance_ids=("shield-1", "shield-2", "shield-3"),
        shield_moves=(
            EvidenceZoneMove("shield-1", "p2", "p2-shields", "p2-hand"),
            EvidenceZoneMove("shield-2", "p2", "p2-shields", "p2-graveyard", ("s-back-replacement-2",)),
            EvidenceZoneMove("shield-3", "p2", "p2-shields", "p2-hand"),
        ),
    )


def attack_binding(target):
    return replace(
        binding(),
        event_id="attack-event-3",
        action_kind=EvidenceActionKind.ATTACK_DECLARATION,
        rule_clauses=(
            "506.1a", "506.1b", "506.1c", "506.1d", "506.1e",
            "506.3a", "506.3b", "506.3c", "506.3d", "506.3e",
        ),
        attack_target=target,
    )


def forge_dataclass(instance, **overrides):
    forged = object.__new__(type(instance))
    for name in type(instance).__dataclass_fields__:
        object.__setattr__(forged, name, overrides.get(name, getattr(instance, name)))
    return forged


class EvidenceBindingTests(unittest.TestCase):
    def test_attack_target_rejects_string_subclasses(self):
        class StringSubclass(str):
            pass

        invalid_targets = (
            EvidenceTarget(EvidenceTargetKind.PLAYER, player_id="p1"),
            EvidenceTarget(
                EvidenceTargetKind.CARD_INSTANCE,
                card_instance_id="target-card",
                zone_id="battle-zone",
                effective_face_id="face-a",
            ),
        )
        forged_player = forge_dataclass(
            invalid_targets[0], player_id=StringSubclass("p1")
        )
        forged_card = forge_dataclass(
            invalid_targets[1], effective_face_id=StringSubclass("face-a")
        )
        for target in (forged_player, forged_card):
            with self.subTest(target=target):
                with self.assertRaises(ValueError):
                    EvidenceTarget.__post_init__(target)

    def test_deck_out_evaluator_cannot_authorize_mana_charge(self):
        # Ver.1.55 104.2b is a GAME_OUTCOME rule only. Its registered
        # evaluator must never mint a MANA_CHARGE receipt, even when the
        # caller supplies a syntactically valid charge binding.
        charge = mana_charge_binding()
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "山札切れの勝利条件",
            "総合ゲームルール Ver.1.55 104.2b",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(
                charge, decision, "official.deck-out.104.2b"
            )
        )

    def test_production_registry_is_closed_to_deck_out_only(self):
        # Ver.1.55 104.2b is the sole production registration at this
        # integration stage. Specialist/test adapters must not widen it.
        self.assertEqual(
            set(_AUDITED_EVALUATOR_RULES),
            {"official.deck-out.104.2b"},
        )
        actions = _AUDITED_EVALUATOR_RULES["official.deck-out.104.2b"]
        self.assertEqual(
            set(actions),
            {EvidenceActionKind.GAME_OUTCOME},
        )
        self.assertEqual(
            actions[EvidenceActionKind.GAME_OUTCOME],
            frozenset({"104.2b"}),
        )
        with self.assertRaises(TypeError):
            _AUDITED_EVALUATOR_RULES["unreviewed.evaluator"] = {}

    def test_mana_charge_limit_requires_explicit_rule_or_effect_provenance(self):
        valid = mana_charge_binding()
        with self.assertRaisesRegex(ValueError, "根拠種別"):
            replace(valid, mana_charge_limit_source=None)
        with self.assertRaisesRegex(ValueError, "根拠が一致"):
            replace(valid, mana_charge_limit=2)
        with self.assertRaisesRegex(ValueError, "根拠が一致"):
            replace(
                valid,
                mana_charge_limit_source=EvidenceManaChargeLimitSource.CONTINUOUS_EFFECT,
            )
        effect_bound = replace(
            valid,
            mana_charge_limit=2,
            mana_charge_limit_source=EvidenceManaChargeLimitSource.CONTINUOUS_EFFECT,
            mana_charge_limit_effect_ids=("continuous-charge-limit-7",),
        )
        self.assertEqual(effect_bound.mana_charge_limit, 2)
        self.assertEqual(
            effect_bound.mana_charge_limit_effect_ids,
            ("continuous-charge-limit-7",),
        )
        with self.assertRaisesRegex(ValueError, "重複のないID"):
            replace(
                effect_bound,
                mana_charge_limit_effect_ids=(
                    "continuous-charge-limit-7", "continuous-charge-limit-7"
                ),
            )

    def test_mana_charge_requires_effective_face_identity(self):
        with self.assertRaisesRegex(ValueError, "実効カード面ID"):
            replace(mana_charge_binding(), effective_face_id=None)

    def test_physical_card_actions_require_definition_identity(self):
        valid = mana_charge_binding()
        with self.assertRaisesRegex(ValueError, "card_definition_id"):
            replace(valid, card_definition_id=None)
        with self.assertRaisesRegex(ValueError, "card_definition_id"):
            replace(valid, card_definition_id="")

    def test_mana_charge_requires_live_turn_cursor_and_resolved_charge_limit(self):
        valid = mana_charge_binding()
        class StringSubclass(str):
            pass

        invalid = (
            {"mana_turn_player_id": StringSubclass("p1")},
            {"mana_turn_step": StringSubclass("mana_charge")},
            {"mana_turn_number": None},
            {"mana_turn_player_id": "p2"},
            {"mana_turn_step": "main"},
            {"mana_charges_used": None},
            {"mana_charge_limit": None},
            {"mana_charges_used": 1, "mana_charge_limit": 1},
        )
        for changes in invalid:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    replace(valid, **changes)

    def test_mana_charge_receipt_binds_turn_and_charge_count(self):
        expected = replace(
            mana_charge_binding(),
            mana_charge_limit=2,
            mana_charge_limit_source=EvidenceManaChargeLimitSource.CONTINUOUS_EFFECT,
            mana_charge_limit_effect_ids=("continuous-charge-limit-7",),
        )
        with _test_evaluator():
            issuer = EvidenceIssuer()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            for mismatch in (
                replace(expected, mana_turn_number=5),
                forge_dataclass(expected, mana_turn_player_id="p2"),
                replace(expected, mana_charges_used=1),
                replace(expected, mana_charge_limit=3),
                replace(
                    expected,
                    mana_charge_limit_effect_ids=("different-continuous-effect-8",),
                ),
            ):
                self.assertIs(issuer.consume(receipt, mismatch).status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.LEGAL)

    def test_mana_charge_receipt_binds_destination_card_civilizations_and_replacement(self):
        expected = mana_charge_binding()
        with _test_evaluator():
            issuer = EvidenceIssuer()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)
            mismatches = (
                replace(expected, destination_zone_id="other-mana-zone"),
                replace(expected, whole_card_civilizations=("火",)),
                replace(expected, placement_outcome=EvidencePlacementOutcome.REPLACEMENT_APPLIED,
                        placement_effect_ids=("replacement-1",)),
            )
            for mismatch in mismatches:
                self.assertIs(issuer.consume(receipt, mismatch).status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.LEGAL)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.UNKNOWN)

            replaced = replace(
                expected,
                placement_outcome=EvidencePlacementOutcome.REPLACEMENT_APPLIED,
                placement_effect_ids=("replacement-1",),
            )
            replacement_issuer = EvidenceIssuer()
            replacement_receipt, replacement_issued = replacement_issuer.issue(
                verified_evaluation(replaced)
            )
            self.assertIs(replacement_issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(replacement_receipt)
            self.assertIs(
                replacement_issuer.consume(replacement_receipt, replaced).status,
                DecisionStatus.LEGAL,
            )

    def test_mana_charge_rejects_incomplete_or_inconsistent_placement_facts(self):
        valid = mana_charge_binding()
        with self.assertRaises(ValueError):
            replace(valid, destination_zone_id=None)
        with self.assertRaises(ValueError):
            replace(valid, whole_card_civilizations=("火", "火"))
        with self.assertRaises(ValueError):
            replace(valid, whole_card_civilizations=("無色",))
        with self.assertRaises(ValueError):
            replace(valid, placement_outcome=None)
        with self.assertRaises(ValueError):
            replace(valid, placement_outcome=EvidencePlacementOutcome.REPLACEMENT_APPLIED)
        with self.assertRaises(ValueError):
            replace(valid, placement_effect_ids=("replacement-1",))
        with self.assertRaises(ValueError):
            replace(valid, destination_zone_id="p1-hand")

    def test_non_mana_charge_action_cannot_carry_placement_facts(self):
        with self.assertRaises(ValueError):
            replace(binding(), destination_zone_id="p1-mana")
        with self.assertRaises(ValueError):
            replace(binding(), whole_card_civilizations=("火",))
        with self.assertRaises(ValueError):
            replace(binding(), placement_outcome=EvidencePlacementOutcome.NO_REPLACEMENT)


    def test_mana_payment_binds_exact_zone_and_physical_sources(self):
        expected = payment_binding()
        self.assertEqual(expected.payment_mana_zone_id, "p1-mana")
        self.assertEqual(
            tuple(source.card_instance_id for source in expected.payment_sources),
            ("mana-light", "mana-water", "mana-generic"),
        )
        with _test_evaluator():
            issuer = EvidenceIssuer()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)
            mismatches = (
                replace(expected, payment_mana_zone_id="other-mana-zone"),
                replace(expected, payment_sources=(
                    EvidencePaymentSource("other-light-card", "光"),
                    expected.payment_sources[1],
                    expected.payment_sources[2],
                )),
                replace(expected, payment_sources=(
                    EvidencePaymentSource("mana-light", "水"),
                    EvidencePaymentSource("mana-water", "光"),
                    expected.payment_sources[2],
                )),
            )
            for mismatch in mismatches:
                self.assertIs(
                    issuer.consume(receipt, mismatch).status,
                    DecisionStatus.UNKNOWN,
                )
            self.assertIs(
                issuer.consume(receipt, expected).status,
                DecisionStatus.LEGAL,
            )
            self.assertIs(
                issuer.consume(receipt, expected).status,
                DecisionStatus.UNKNOWN,
            )

    def test_mana_payment_rejects_duplicate_or_incomplete_sources(self):
        valid = payment_binding()
        with self.assertRaises(ValueError):
            replace(valid, payment_sources=(
                valid.payment_sources[0],
                valid.payment_sources[0],
                valid.payment_sources[2],
            ))
        with self.assertRaises(ValueError):
            replace(valid, payment_sources=(
                EvidencePaymentSource("mana-light", "光"),
                EvidencePaymentSource("mana-generic", None),
            ))
        with self.assertRaises(ValueError):
            replace(valid, payment_sources=(
                EvidencePaymentSource("mana-light", "光"),
                EvidencePaymentSource("mana-water", "光"),
                valid.payment_sources[2],
            ))
        with self.assertRaises(ValueError):
            replace(valid, payment_mana_zone_id="")
        with self.assertRaises(ValueError):
            EvidencePaymentSource("mana-bad", [])

    def test_payment_source_is_revalidated_when_nested_object_is_forged(self):
        valid = payment_binding()
        forged_source = forge_dataclass(
            valid.payment_sources[0], assigned_civilization="invalid"
        )
        forged = forge_dataclass(
            valid,
            payment_sources=(forged_source, *valid.payment_sources[1:]),
        )
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 " + " ".join(valid.rule_clauses),
        )
        with _test_evaluator():
            self.assertIsNone(
                _make_verified_rule_evaluation(
                    forged, decision, "test-only.evidence-ledger"
                )
            )

    def test_non_payment_action_cannot_carry_payment_sources(self):
        with self.assertRaises(ValueError):
            replace(
                binding(),
                payment_mana_zone_id="p1-mana",
                payment_sources=(EvidencePaymentSource("mana-1", None),),
            )

    def test_combat_and_shield_receipts_require_distinct_parent_attack_event(self):
        for candidate in (battle_binding(), shield_binding()):
            self.assertTrue(candidate.parent_event_id)
            self.assertNotEqual(candidate.parent_event_id, candidate.event_id)
            for invalid_parent in (None, "", candidate.event_id):
                with self.subTest(action_kind=candidate.action_kind, parent=invalid_parent):
                    with self.assertRaises(ValueError):
                        replace(candidate, parent_event_id=invalid_parent)
        with self.assertRaises(ValueError):
            replace(binding(), parent_event_id="attack-event-3")

    def test_parent_attack_event_is_bound_for_battle_and_shield_receipts(self):
        with _test_evaluator():
            for candidate in (battle_binding(), shield_binding()):
                with self.subTest(action_kind=candidate.action_kind):
                    issuer = EvidenceIssuer()
                    receipt, issued = issuer.issue(verified_evaluation(candidate))
                    self.assertIsNotNone(receipt)
                    self.assertIs(issued.status, DecisionStatus.LEGAL)
                    mismatched_parent = replace(
                        candidate, parent_event_id="different-parent-attack-event"
                    )
                    self.assertIs(
                        issuer.consume(receipt, mismatched_parent).status,
                        DecisionStatus.UNKNOWN,
                    )
                    self.assertIs(
                        issuer.consume(receipt, candidate).status,
                        DecisionStatus.LEGAL,
                    )

    def test_attack_declaration_requires_exactly_one_typed_target(self):
        with self.assertRaises(ValueError):
            replace(
                binding(),
                action_kind=EvidenceActionKind.ATTACK_DECLARATION,
                rule_clauses=("506.1e",),
            )
        player = EvidenceTarget(EvidenceTargetKind.PLAYER, player_id="p2")
        creature = EvidenceTarget(
            EvidenceTargetKind.CARD_INSTANCE,
            card_instance_id="target-card-2",
            zone_id="p2-battle",
            effective_face_id="target-face",
        )
        self.assertEqual(attack_binding(player).attack_target, player)
        self.assertEqual(attack_binding(creature).attack_target, creature)
        with self.assertRaises(ValueError):
            replace(binding(), attack_target=player)
        with self.assertRaises(ValueError):
            EvidenceTarget(
                EvidenceTargetKind.PLAYER,
                player_id="p2",
                card_instance_id="forged-extra-card",
            )
        with self.assertRaises(ValueError):
            EvidenceTarget(
                EvidenceTargetKind.CARD_INSTANCE,
                card_instance_id="target-card-2",
                zone_id="p2-battle",
            )

    def test_attack_target_identity_is_bound_and_one_use(self):
        player = EvidenceTarget(EvidenceTargetKind.PLAYER, player_id="p2")
        creature = EvidenceTarget(
            EvidenceTargetKind.CARD_INSTANCE,
            card_instance_id="target-card-2",
            zone_id="p2-battle",
            effective_face_id="target-face",
        )
        with _test_evaluator():
            for target in (player, creature):
                with self.subTest(target=target):
                    expected = attack_binding(target)
                    issuer = EvidenceIssuer()
                    receipt, issued = issuer.issue(verified_evaluation(expected))
                    self.assertIsNotNone(receipt)
                    self.assertIs(issued.status, DecisionStatus.LEGAL)
                    other = (
                        EvidenceTarget(EvidenceTargetKind.PLAYER, player_id="p1")
                        if target.kind is EvidenceTargetKind.PLAYER
                        else replace(target, card_instance_id="different-target-card")
                    )
                    self.assertIs(
                        issuer.consume(receipt, replace(expected, attack_target=other)).status,
                        DecisionStatus.UNKNOWN,
                    )
                    self.assertIs(
                        issuer.consume(receipt, expected).status,
                        DecisionStatus.LEGAL,
                    )
                    self.assertIs(
                        issuer.consume(receipt, expected).status,
                        DecisionStatus.UNKNOWN,
                    )

    def test_revalidates_forged_nested_attack_target_before_mint(self):
        valid = attack_binding(
            EvidenceTarget(EvidenceTargetKind.PLAYER, player_id="p2")
        )
        forged_target = forge_dataclass(
            valid.attack_target, card_instance_id="forged-extra-card"
        )
        forged_binding = forge_dataclass(valid, attack_target=forged_target)
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 " + " ".join(valid.rule_clauses),
        )
        with _test_evaluator():
            self.assertIsNone(
                _make_verified_rule_evaluation(
                    forged_binding, decision, "test-only.evidence-ledger"
                )
            )

    def test_revalidates_forged_nested_battle_participant_before_mint(self):
        valid = battle_binding()
        forged_attacker = forge_dataclass(
            valid.participants[0], effective_face_id=None
        )
        forged_binding = forge_dataclass(
            valid, participants=(forged_attacker, valid.participants[1])
        )
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 " + " ".join(valid.rule_clauses),
        )
        with _test_evaluator():
            self.assertIsNone(
                _make_verified_rule_evaluation(
                    forged_binding, decision, "test-only.evidence-ledger"
                )
            )

    def test_rejects_bool_revision_and_untrusted_rule_version(self):
        with self.assertRaises(ValueError):
            replace(binding(), state_revision=True)
        with self.assertRaises(ValueError):
            replace(binding(), rule_version="1.54")

    def test_rejects_non_official_source(self):
        with self.assertRaises(ValueError):
            replace(binding(), official_source_url="https://example.invalid/rules.pdf")

    def test_rejects_same_domain_but_unapproved_official_urls(self):
        for url in (
            "https://dm.takaratomy.co.jp/other.pdf",
            "https://dm.takaratomy.co.jp.evil.invalid/img/dm_rule_20261214.pdf",
            OFFICIAL_RULE_PDF + "?download=1",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    replace(binding(), official_source_url=url)

    def test_forged_binding_with_unapproved_url_cannot_mint(self):
        forged = object.__new__(EvidenceBinding)
        for name, value in (
            ("game_id", "forged-game"),
            ("state_revision", 1),
            ("player_id", "p1"),
            ("card_instance_id", "card-1"),
            ("execution_id", "exec-1"),
            ("event_id", "event-1"),
            ("action_kind", EvidenceActionKind.CARD_EXECUTION),
            ("source_zone_id", "hand"),
            ("effective_face_id", "face-1"),
            ("rule_version", "1.55"),
            ("rule_clauses", ("601.1a",)),
            ("official_source_url", "https://dm.takaratomy.co.jp/other.pdf"),
        ):
            object.__setattr__(forged, name, value)
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "forged binding",
            "総合ゲームルール Ver.1.55 601.1a",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(forged, decision, "integration.card-execution")
        )

    def test_rejects_malformed_binding_missing_required_fields(self):
        forged = object.__new__(EvidenceBinding)
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 601.1a-601.1g",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(forged, decision, "integration.card-execution")
        )

    def test_production_evaluator_registry_is_read_only(self):
        self.assertEqual(
            set(_AUDITED_EVALUATOR_RULES), {"official.deck-out.104.2b"}
        )
        with self.assertRaises(TypeError):
            _AUDITED_EVALUATOR_RULES["caller-injected"] = {}
        with self.assertRaises(TypeError):
            _AUDITED_EVALUATOR_RULES["official.deck-out.104.2b"][EvidenceActionKind.GAME_OUTCOME] = frozenset()

    def test_card_execution_evaluator_remains_unregistered_and_fails_closed(self):
        self.assertNotIn("integration.card-execution", _AUDITED_EVALUATOR_RULES)
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "caller-created decision is not authoritative",
            "総合ゲームルール Ver.1.55 601.1a-601.1g",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(binding(), decision, "integration.card-execution")
        )
        issuer = EvidenceIssuer()
        receipt, result = issuer.issue(None)
        self.assertIsNone(receipt)
        self.assertIs(result.status, DecisionStatus.UNKNOWN)

    def test_rejects_evaluator_action_kind_mismatch(self):
        mismatched = payment_binding()
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 601.1a-601.1g",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(mismatched, decision, "integration.card-execution")
        )

    def test_rejects_clause_outside_registered_action_allowlist(self):
        mismatched = replace(binding(), rule_clauses=("601.1a", "601.1z"))
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test",
            "総合ゲームルール Ver.1.55 601.1a-601.1g 601.1z",
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(mismatched, decision, "integration.card-execution")
        )

    def test_requires_exact_official_clause_in_evaluation(self):
        with _test_evaluator():
            current = binding()
            decision = RuleDecision(
                DecisionStatus.LEGAL,
                "not enough cited authority",
                "総合ゲームルール Ver.1.55 601.1a",
            )
            self.assertIsNone(
                _make_verified_rule_evaluation(current, decision, "adapter")
            )

    def test_cost_provenance_fields_are_strict_and_unique(self):
        with self.assertRaises(ValueError):
            replace(binding(), effective_cost=True)
        with self.assertRaises(ValueError):
            replace(binding(), effective_cost=-1)
        with self.assertRaises(ValueError):
            replace(binding(), required_civilizations=["闇"])
        with self.assertRaises(ValueError):
            replace(binding(), required_civilizations=("闇", "闇"))
        with self.assertRaises(ValueError):
            replace(binding(), applied_effect_ids=("effect-1", "effect-1"))
        with self.assertRaises(ValueError):
            replace(binding(), applied_effect_ids=["effect-1"])

    def test_battle_binding_requires_typed_official_outcome_and_rejects_outcome_on_other_actions(self):
        valid = battle_binding()
        for outcome in EvidenceBattleOutcome:
            with self.subTest(outcome=outcome):
                candidate = battle_binding(outcome)
                self.assertEqual(candidate.battle_outcome, outcome)
        with self.assertRaises(ValueError):
            replace(valid, battle_outcome=None)
        with self.assertRaises(ValueError):
            replace(binding(), battle_outcome=EvidenceBattleOutcome.ATTACKER_WINS)
        with self.assertRaises(ValueError):
            replace(shield_binding(), battle_outcome=EvidenceBattleOutcome.ATTACKER_WINS)

    def test_battle_binding_requires_canonical_distinct_participants(self):
        valid = battle_binding()
        self.assertEqual(
            tuple(p.role for p in valid.participants),
            (EvidenceParticipantRole.ATTACKER, EvidenceParticipantRole.BLOCKER),
        )
        with self.assertRaises(ValueError):
            replace(valid, participants=())
        with self.assertRaises(ValueError):
            replace(valid, participants=(valid.participants[0], replace(
                valid.participants[1], card_instance_id=valid.participants[0].card_instance_id
            )))
        with self.assertRaises(ValueError):
            replace(valid, participants=tuple(reversed(valid.participants)))
        with self.assertRaises(ValueError):
            replace(valid, participants=(replace(valid.participants[0], player_id="p2"), valid.participants[1]))
        with self.assertRaises(ValueError):
            replace(valid, participants=(valid.participants[0], replace(valid.participants[1], player_id="p1")))
        with self.assertRaises(ValueError):
            replace(valid, participants=(replace(valid.participants[0], effective_face_id=None), valid.participants[1]))
        with self.assertRaises(ValueError):
            replace(valid, card_instance_id="different-attacker")
        with self.assertRaises(ValueError):
            replace(
                valid,
                participants=(
                    replace(valid.participants[0], zone_id="stale-or-foreign-zone"),
                    valid.participants[1],
                ),
            )

    def test_battle_binding_requires_complete_loser_disposition_and_exact_move_identity(self):
        valid = battle_binding()
        self.assertEqual(
            tuple(move.card_instance_id for move in valid.battle_moves),
            ("physical-card-8",),
        )
        invalid_mutations = (
            lambda: replace(valid, battle_moves=()),
            lambda: replace(valid, battle_unmoved_loser_ids=("physical-card-7",)),
            lambda: replace(valid, battle_unmoved_loser_ids=("physical-card-8",)),
            lambda: replace(valid, battle_moves=(replace(
                valid.battle_moves[0], source_zone_id="foreign-battle-zone"
            ),)),
            lambda: replace(valid, battle_moves=(replace(
                valid.battle_moves[0], owner_id="p1"
            ),)),
            lambda: replace(valid, battle_moves=(replace(
                valid.battle_moves[0], destination_zone_id="battle-zone-p2"
            ),)),
            lambda: replace(valid, battle_moves=(valid.battle_moves[0], valid.battle_moves[0])),
        )
        for mutate in invalid_mutations:
            with self.subTest(mutation=mutate):
                with self.assertRaises(ValueError):
                    mutate()

        prevented = replace(
            valid, battle_moves=(), battle_unmoved_loser_ids=("physical-card-8",)
        )
        self.assertEqual(prevented.battle_unmoved_loser_ids, ("physical-card-8",))
        both_lost = battle_binding(EvidenceBattleOutcome.BOTH_LOSE)
        self.assertEqual(
            {move.card_instance_id for move in both_lost.battle_moves},
            {"physical-card-7", "physical-card-8"},
        )
        no_loser = battle_binding(EvidenceBattleOutcome.BOTH_WIN)
        self.assertEqual(no_loser.battle_moves, ())
        self.assertEqual(no_loser.battle_unmoved_loser_ids, ())

    def test_battle_binding_accepts_attacked_creature_as_defender_not_blocker(self):
        valid = battle_binding()
        defender = replace(valid.participants[1], role=EvidenceParticipantRole.DEFENDER)
        defended_battle = replace(valid, participants=(valid.participants[0], defender))
        self.assertEqual(
            tuple(p.role for p in defended_battle.participants),
            (EvidenceParticipantRole.ATTACKER, EvidenceParticipantRole.DEFENDER),
        )
        with self.assertRaises(ValueError):
            replace(
                valid,
                participants=(
                    valid.participants[0],
                    replace(valid.participants[1], role=EvidenceParticipantRole.ATTACKER),
                ),
            )

    def test_shield_binding_requires_complete_ordered_unique_batch(self):
        valid = shield_binding()
        self.assertEqual(valid.ordered_card_instance_ids, ("shield-1", "shield-2", "shield-3"))
        self.assertEqual(tuple(move.destination_zone_id for move in valid.shield_moves),
                         ("p2-hand", "p2-graveyard", "p2-hand"))
        with self.assertRaises(ValueError):
            replace(valid, batch_id=None)
        with self.assertRaises(ValueError):
            replace(valid, ordered_card_instance_ids=("shield-1", "shield-1"))
        with self.assertRaises(ValueError):
            replace(valid, ordered_card_instance_ids=("other-first", "shield-2"))
        with self.assertRaises(ValueError):
            replace(valid, participants=(battle_binding().participants[0],))
        with self.assertRaises(ValueError):
            replace(valid, shield_moves=valid.shield_moves[:-1])
        with self.assertRaises(ValueError):
            replace(valid, shield_moves=(valid.shield_moves[1], valid.shield_moves[0], valid.shield_moves[2]))
        with self.assertRaises(ValueError):
            replace(valid, shield_moves=(valid.shield_moves[0], valid.shield_moves[0], valid.shield_moves[2]))
        with self.assertRaises(ValueError):
            replace(valid, shield_moves=(replace(valid.shield_moves[1], owner_id="p1"), *valid.shield_moves[1:]))
        with self.assertRaises(ValueError):
            replace(valid, shield_moves=(replace(valid.shield_moves[1], source_zone_id="other-shields"), *valid.shield_moves[1:]))
        with self.assertRaises(ValueError):
            EvidenceZoneMove("shield-x", "p2", "p2-shields", "p2-graveyard", ("r", "r"))

    def test_shield_receipt_binds_each_destination_and_replacement_and_is_one_use(self):
        expected = shield_binding()
        with _test_evaluator():
            issuer = EvidenceIssuer()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)
            mismatches = (
                replace(expected, shield_moves=(expected.shield_moves[0],
                    replace(expected.shield_moves[1], destination_zone_id="p2-hand"), expected.shield_moves[2])),
                replace(expected, shield_moves=(expected.shield_moves[0],
                    replace(expected.shield_moves[1], applied_replacement_effect_ids=("other-effect",)), expected.shield_moves[2])),
            )
            for mismatch in mismatches:
                self.assertIs(issuer.consume(receipt, mismatch).status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.LEGAL)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.UNKNOWN)

    def test_battle_and_shield_bindings_are_not_yet_issuable(self):
        issuer = EvidenceIssuer()
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "caller-created decision is not an audited evaluator",
            "総合ゲームルール Ver.1.55 115.3a 115.3b 509.2 509.3",
        )
        for candidate in (battle_binding(), shield_binding()):
            with self.subTest(action_kind=candidate.action_kind):
                self.assertIsNone(
                    _make_verified_rule_evaluation(
                        candidate, decision, "integration.card-execution"
                    )
                )
                receipt, result = issuer.issue(None)
                self.assertIsNone(receipt)
                self.assertIs(result.status, DecisionStatus.UNKNOWN)

    def test_rejects_untyped_action_kind(self):
        with self.assertRaises(ValueError):
            replace(binding(), action_kind="card_execution")

    def test_clause_match_uses_complete_tokens_not_substrings(self):
        with _test_evaluator():
            current = binding()
            decision = RuleDecision(
                DecisionStatus.LEGAL,
                "incorrect clause token",
                "総合ゲームルール Ver.1.55 1601.1a-1601.1g",
            )
            self.assertIsNone(
                _make_verified_rule_evaluation(current, decision, "adapter")
            )

    def test_authorization_rejects_subclassed_binding_and_decision(self):
        class DerivedBinding(EvidenceBinding):
            pass

        class DerivedDecision(RuleDecision):
            pass

        current = binding()
        derived_binding = DerivedBinding(**{
            name: getattr(current, name)
            for name in EvidenceBinding.__dataclass_fields__
        })
        decision = RuleDecision(
            DecisionStatus.LEGAL,
            "test decision",
            "総合ゲームルール Ver.1.55 " + " ".join(current.rule_clauses),
        )
        derived_decision = DerivedDecision(
            decision.status, decision.reason, decision.rule_reference
        )

        self.assertIsNone(
            _make_verified_rule_evaluation(
                derived_binding, decision, "test-only.evidence-ledger"
            )
        )
        self.assertIsNone(
            _make_verified_rule_evaluation(
                current, derived_decision, "test-only.evidence-ledger"
            )
        )

    def test_unknown_or_illegal_decision_cannot_mint(self):
        issuer = EvidenceIssuer()
        for status in (DecisionStatus.UNKNOWN, DecisionStatus.ILLEGAL):
            evaluation = _make_verified_rule_evaluation(
                binding(),
                RuleDecision(status, "not legal", "総合ゲームルール Ver.1.55 601.1a-601.1g"),
                "adapter",
            )
            self.assertIsNone(evaluation)
            receipt, decision = issuer.issue(evaluation)
            self.assertIsNone(receipt)
            self.assertIs(decision.status, DecisionStatus.UNKNOWN)


class EvidenceIssuerTests(unittest.TestCase):
    def test_plain_decision_and_caller_boolean_cannot_issue(self):
        issuer = EvidenceIssuer()
        for value in (None, True, False, RuleDecision(
            DecisionStatus.LEGAL, "caller claim", "総合ゲームルール Ver.1.55 601.1a-601.1g"
        )):
            receipt, decision = issuer.issue(value)
            self.assertIsNone(receipt)
            self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_receipt_constructor_is_not_public(self):
        with self.assertRaises(TypeError):
            RuleEvidence(binding(), 1, 1, "forged")

    def test_issuer_rejects_subclassed_evaluation_and_expected_binding(self):
        with _test_evaluator():
            expected = binding()
            evaluation = verified_evaluation(expected)

            class DerivedEvaluation(_VerifiedRuleEvaluation):
                pass

            derived_evaluation = object.__new__(DerivedEvaluation)
            for name in ("binding", "decision", "evaluator_id", "_seal"):
                object.__setattr__(derived_evaluation, name, getattr(evaluation, name))

            issuer = EvidenceIssuer()
            rejected, decision = issuer.issue(derived_evaluation)
            self.assertIsNone(rejected)
            self.assertIs(decision.status, DecisionStatus.UNKNOWN)

            receipt, issued = issuer.issue(evaluation)
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)

            class DerivedBinding(EvidenceBinding):
                pass

            derived_binding = object.__new__(DerivedBinding)
            for name in EvidenceBinding.__dataclass_fields__:
                object.__setattr__(derived_binding, name, getattr(expected, name))

            self.assertIs(
                issuer.consume(receipt, derived_binding).status,
                DecisionStatus.UNKNOWN,
            )
            self.assertIs(
                issuer.consume(receipt, expected).status,
                DecisionStatus.LEGAL,
            )

    def test_same_binding_cannot_be_issued_twice(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            expected = binding()
            evaluation = verified_evaluation(expected)

            first_receipt, first_decision = issuer.issue(evaluation)
            duplicate_receipt, duplicate_decision = issuer.issue(evaluation)

            self.assertIs(first_decision.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(first_receipt)
            self.assertIsNone(duplicate_receipt)
            self.assertIs(duplicate_decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(first_receipt, expected).status, DecisionStatus.LEGAL)

    def test_exact_binding_is_consumed_once(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            expected = binding()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)
            consumed = issuer.consume(receipt, expected)
            self.assertIs(consumed.status, DecisionStatus.LEGAL)
            replay = issuer.consume(receipt, expected)
            self.assertIs(replay.status, DecisionStatus.UNKNOWN)

    def test_mismatched_binding_does_not_consume_valid_receipt(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            expected = binding()
            receipt, _ = issuer.issue(verified_evaluation(expected))
            mismatches = (
                replace(expected, game_id="another-game"),
                replace(expected, state_revision=13),
                replace(expected, player_id="p2"),
                replace(expected, card_instance_id="different-card"),
                replace(expected, card_definition_id="different-definition"),
                replace(expected, execution_id="different-execution"),
                replace(expected, event_id="different-event"),
                payment_binding(),
                replace(expected, source_zone_id="other-zone"),
                replace(expected, effective_face_id="other-face"),
                replace(expected, effective_cost=3),
                replace(expected, required_civilizations=("火",)),
                replace(expected, applied_effect_ids=("different-effect",)),
            )
            for mismatch in mismatches:
                with self.subTest(mismatch=mismatch):
                    result = issuer.consume(receipt, mismatch)
                    self.assertIs(result.status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.LEGAL)

    def test_payment_receipt_binds_exact_mana_zone_source_ids_assignments_and_order(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            expected = payment_binding()
            receipt, issued = issuer.issue(verified_evaluation(expected))
            self.assertIs(issued.status, DecisionStatus.LEGAL)
            self.assertIsNotNone(receipt)

            mismatches = (
                replace(expected, payment_mana_zone_id="another-mana-zone"),
                replace(
                    expected,
                    payment_sources=(
                        EvidencePaymentSource("different-light-card", "光"),
                        expected.payment_sources[1],
                        expected.payment_sources[2],
                    ),
                ),
                replace(
                    expected,
                    payment_sources=(
                        EvidencePaymentSource("mana-light", "水"),
                        EvidencePaymentSource("mana-water", "光"),
                        expected.payment_sources[2],
                    ),
                ),
                replace(expected, payment_sources=tuple(reversed(expected.payment_sources))),
            )
            for mismatch in mismatches:
                with self.subTest(mismatch=mismatch):
                    self.assertIs(
                        issuer.consume(receipt, mismatch).status,
                        DecisionStatus.UNKNOWN,
                    )

            self.assertIs(
                issuer.consume(receipt, expected).status,
                DecisionStatus.LEGAL,
            )
            self.assertIs(
                issuer.consume(receipt, expected).status,
                DecisionStatus.UNKNOWN,
            )

    def test_other_issuer_cannot_consume_receipt(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            other = EvidenceIssuer()
            expected = binding()
            receipt, _ = issuer.issue(verified_evaluation(expected))
            self.assertIs(other.consume(receipt, expected).status, DecisionStatus.UNKNOWN)
            self.assertIs(issuer.consume(receipt, expected).status, DecisionStatus.LEGAL)

    def test_forged_or_unknown_receipt_fails_closed(self):
        issuer = EvidenceIssuer()
        self.assertIs(issuer.consume(None, binding()).status, DecisionStatus.UNKNOWN)
        forged = object.__new__(RuleEvidence)
        self.assertIs(issuer.consume(forged, binding()).status, DecisionStatus.UNKNOWN)

    def test_forged_evaluation_object_cannot_issue(self):
        issuer = EvidenceIssuer()
        forged = object.__new__(_VerifiedRuleEvaluation)
        receipt, decision = issuer.issue(forged)
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_concurrent_consumption_succeeds_exactly_once(self):
        with _test_evaluator():
            issuer = EvidenceIssuer()
            expected = binding()
            receipt, _ = issuer.issue(verified_evaluation(expected))
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: issuer.consume(receipt, expected), range(8)))
            legal_count = sum(result.status is DecisionStatus.LEGAL for result in results)
            unknown_count = sum(result.status is DecisionStatus.UNKNOWN for result in results)
            self.assertEqual(legal_count, 1)
            self.assertEqual(unknown_count, 7)


    def test_multi_card_battle_and_shield_receipts_bind_every_ordered_identity_and_are_one_use(self):
        for expected in (battle_binding(), shield_binding()):
            with self.subTest(action_kind=expected.action_kind), _test_evaluator():
                issuer = EvidenceIssuer()
                receipt, issued = issuer.issue(verified_evaluation(expected))
                self.assertIs(issued.status, DecisionStatus.LEGAL)
                self.assertIsNotNone(receipt)

                if expected.action_kind is EvidenceActionKind.BATTLE_COMMIT:
                    changed_participant = replace(
                        expected.participants[1], zone_id="different-battle-zone"
                    )
                    mismatches = (
                        replace(
                            expected,
                            participants=(expected.participants[0], changed_participant),
                            battle_moves=(replace(
                                expected.battle_moves[0],
                                source_zone_id="different-battle-zone",
                            ),),
                        ),
                        replace(expected, parent_event_id="different-parent-attack"),
                    )
                else:
                    mismatches = (
                        replace(
                            expected,
                            ordered_card_instance_ids=(
                                "shield-1", "different-shield", "shield-3"
                            ),
                            shield_moves=(
                                expected.shield_moves[0],
                                replace(
                                    expected.shield_moves[1],
                                    card_instance_id="different-shield",
                                ),
                                expected.shield_moves[2],
                            ),
                        ),
                        replace(expected, batch_id="different-shield-batch"),
                        replace(expected, parent_event_id="different-parent-attack"),
                    )

                for mismatch in mismatches:
                    with self.subTest(mismatch=mismatch):
                        self.assertIs(
                            issuer.consume(receipt, mismatch).status,
                            DecisionStatus.UNKNOWN,
                        )

                self.assertIs(
                    issuer.consume(receipt, expected).status,
                    DecisionStatus.LEGAL,
                )
                self.assertIs(
                    issuer.consume(receipt, expected).status,
                    DecisionStatus.UNKNOWN,
                )


    def test_trusted_mana_turn_context_requires_live_cursor_and_resolved_limit(self):
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(),
            active_player_id="p1",
            revision=7,
            turn_cursor=TurnCursor(4, "p1", TurnStep.MANA_CHARGE),
            mana_charges_used=0,
            mana_charge_limit=1,
        )
        context = resolve_trusted_mana_charge_turn_context(state, "p1")
        self.assertIsNotNone(context)
        self.assertEqual(
            (
                context.game_id,
                context.state_revision,
                context.player_id,
                context.turn_number,
                context.turn_step,
                context.mana_charges_used,
                context.mana_charge_limit,
            ),
            (state.game_id, 7, "p1", 4, "mana_charge", 0, 1),
        )

        unresolved = replace(state, mana_charge_limit=None)
        exhausted = replace(state, mana_charges_used=1)
        boolean_used_count = replace(state, mana_charges_used=True)
        boolean_limit = replace(state, mana_charge_limit=True)
        boolean_revision = replace(state, revision=True)
        negative_revision = replace(state, revision=-1)
        wrong_step = replace(
            state, turn_cursor=TurnCursor(4, "p1", TurnStep.MAIN)
        )
        wrong_player = replace(
            state, turn_cursor=TurnCursor(4, "p2", TurnStep.MANA_CHARGE),
            active_player_id="p2",
        )
        for candidate, player in (
            (unresolved, "p1"),
            (exhausted, "p1"),
            (boolean_used_count, "p1"),
            (boolean_limit, "p1"),
            (boolean_revision, "p1"),
            (negative_revision, "p1"),
            (wrong_step, "p1"),
            (wrong_player, "p1"),
        ):
            with self.subTest(candidate=candidate):
                self.assertIsNone(
                    resolve_trusted_mana_charge_turn_context(candidate, player)
                )

        self.assertIsNone(
            resolve_trusted_mana_charge_turn_context(object(), "p1")
        )

        class PlayerIdString(str):
            pass

        self.assertIsNone(
            resolve_trusted_mana_charge_turn_context(state, PlayerIdString("p1"))
        )


    def test_trusted_mana_turn_context_fails_closed_when_structure_validation_raises(self):
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(),
            active_player_id="p1",
            revision=7,
            turn_cursor=TurnCursor(4, "p1", TurnStep.MANA_CHARGE),
            mana_charges_used=0,
            mana_charge_limit=1,
        )
        with patch.object(
            GameState,
            "validate_structure",
            side_effect=RuntimeError("unexpected validator failure"),
        ):
            self.assertIsNone(
                resolve_trusted_mana_charge_turn_context(state, "p1")
            )

    def test_trusted_mana_turn_context_rejects_forged_turn_number_types(self):
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(),
            active_player_id="p1",
            revision=7,
            turn_cursor=TurnCursor(4, "p1", TurnStep.MANA_CHARGE),
            mana_charges_used=0,
            mana_charge_limit=1,
        )
        for invalid_turn_number in (True, 0, -1):
            with self.subTest(turn_number=invalid_turn_number):
                forged_cursor = forge_dataclass(
                    state.turn_cursor, turn_number=invalid_turn_number
                )
                candidate = replace(state, turn_cursor=forged_cursor)
                self.assertIsNone(
                    resolve_trusted_mana_charge_turn_context(candidate, "p1")
                )



    def test_mana_charge_turn_context_rejects_forged_values(self):
        valid = {
            "game_id": "game-1",
            "state_revision": 7,
            "player_id": "p1",
            "turn_number": 4,
            "turn_step": "mana_charge",
            "mana_charges_used": 0,
            "mana_charge_limit": 1,
        }
        for field, invalid_values in (
            ("game_id", ("", None)),
            ("state_revision", (True, -1)),
            ("player_id", ("", None)),
            ("turn_number", (True, 0, -1)),
            ("turn_step", ("main", None)),
            ("mana_charges_used", (True, -1)),
            ("mana_charge_limit", (True, -1)),
        ):
            for invalid in invalid_values:
                with self.subTest(field=field, value=invalid):
                    candidate = dict(valid)
                    candidate[field] = invalid
                    with self.assertRaises(ValueError):
                        ManaChargeTurnContext(**candidate)

        exhausted = dict(valid, mana_charges_used=1, mana_charge_limit=1)
        with self.assertRaises(ValueError):
            ManaChargeTurnContext(**exhausted)


    def test_nested_evidence_records_reject_string_subclasses(self):
        class UntrustedText(str):
            pass

        valid_participant = EvidenceParticipant(
            EvidenceParticipantRole.ATTACKER, "p1", "card-1", "battle", "face-1"
        )
        with self.assertRaises(ValueError):
            replace(valid_participant, player_id=UntrustedText("p1"))
        with self.assertRaises(ValueError):
            replace(valid_participant, card_instance_id=UntrustedText("card-1"))
        with self.assertRaises(ValueError):
            replace(valid_participant, zone_id=UntrustedText("battle"))
        with self.assertRaises(ValueError):
            replace(valid_participant, effective_face_id=UntrustedText("face-1"))

        valid_move = EvidenceZoneMove("card-1", "p1", "hand", "mana", ("effect-1",))
        for field, value in (
            ("card_instance_id", UntrustedText("card-1")),
            ("owner_id", UntrustedText("p1")),
            ("source_zone_id", UntrustedText("hand")),
            ("destination_zone_id", UntrustedText("mana")),
            ("applied_replacement_effect_ids", (UntrustedText("effect-1"),)),
        ):
            with self.subTest(record="zone_move", field=field):
                with self.assertRaises(ValueError):
                    replace(valid_move, **{field: value})

        valid_payment = EvidencePaymentSource("mana-card", "光")
        with self.assertRaises(ValueError):
            replace(valid_payment, card_instance_id=UntrustedText("mana-card"))
        with self.assertRaises(ValueError):
            replace(valid_payment, assigned_civilization=UntrustedText("光"))


    def test_top_level_evidence_binding_rejects_string_subclasses(self):
        class UntrustedText(str):
            pass

        valid = binding()
        for field in (
            "game_id",
            "player_id",
            "card_instance_id",
            "card_definition_id",
            "execution_id",
            "event_id",
            "source_zone_id",
            "effective_face_id",
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    replace(valid, **{field: UntrustedText(getattr(valid, field))})

        deck_out = replace(
            valid,
            action_kind=EvidenceActionKind.GAME_OUTCOME,
            card_instance_id=None,
            card_definition_id=None,
            effective_face_id=None,
            game_loser_id="p2",
            rule_clauses=("104.2b",),
            effective_cost=None,
            required_civilizations=None,
            applied_effect_ids=(),
        )
        with self.assertRaises(ValueError):
            replace(deck_out, game_loser_id=UntrustedText(deck_out.game_loser_id))


if __name__ == "__main__":
    unittest.main()
