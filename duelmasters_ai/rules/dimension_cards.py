"""Fail-closed planning boundary for Dimension Card assembly (rules 823.1-823.2a).

This module validates only a fully verified, card-specific assembly recipe and
the observed source-zone locations. It does not pay costs, move cards, execute
the resulting card, or infer missing card text/rulings.
"""
from dataclasses import dataclass, replace
from random import SystemRandom

from .status import DecisionStatus, RuleDecision
from ..game.card_definition import AbilityDefinition, CardCatalog, CardDefinition, CardFaceDefinition
from ..game.state import CardComposition, GameState, ZoneKind

SOURCE = "総合ゲームルール Ver.1.55 823.1-823.2a"


DIMENSION_CELL = "ディメンジョン・セル"


def _has_valid_game_state(game_state) -> bool:
    """Accept only a structurally valid engine state; malformed inputs fail closed."""
    if not isinstance(game_state, GameState):
        return False
    try:
        return not game_state.validate_structure()
    except (AttributeError, TypeError, ValueError):
        return False


def evaluate_dimension_cell_standalone_execution(
    *,
    cell_face: CardFaceDefinition,
) -> RuleDecision:
    """Apply 823.1b only after trusted official-source identity is established.

    CardFaceDefinition validates shape, not official provenance. A caller-made
    object containing the Cell marker is not proof of an official card face.
    """
    return RuleDecision(
        DecisionStatus.UNKNOWN,
        "公式カード情報に由来するディメンジョン・セル面の本人性を検証できません",
        SOURCE,
    )


@dataclass(frozen=True)
class DimensionCellCharacteristics:
    """Only characteristics explicitly specified by rule 823.1b."""
    name: None = None
    cost: int = 0
    tribes: tuple[str, ...] = ()


def _verified_dimension_cell_face(runtime_catalog, official_print_id: str):
    """Resolve the Cell face only through the live-validated official catalog."""
    from .official_dimension_card_catalog import RuntimeDimensionCardCatalog

    if not isinstance(runtime_catalog, RuntimeDimensionCardCatalog):
        return None
    if not isinstance(official_print_id, str) or not official_print_id.strip():
        return None
    try:
        if runtime_catalog.validate_runtime_authority():
            return None
        faces = runtime_catalog.physical_faces(official_print_id)
    except (AttributeError, TypeError, ValueError):
        return None
    if not isinstance(faces, tuple) or len(faces) != 2:
        return None
    cell_face, spell_face = faces
    if (not isinstance(cell_face, CardFaceDefinition)
            or cell_face.validate()
            or cell_face.face_id != f"{official_print_id}:cell"
            or cell_face.card_types != (DIMENSION_CELL,)):
        return None
    if (not isinstance(spell_face, CardFaceDefinition)
            or spell_face.validate()
            or spell_face.face_id != f"{official_print_id}:spell"
            or spell_face.card_types != ("ディメンジョン呪文",)):
        return None
    return cell_face


def evaluate_verified_dimension_cell_standalone_execution(
    *,
    runtime_catalog,
    official_print_id: str,
) -> RuleDecision:
    """823.1b: a provenance-verified Dimension Cell cannot be executed alone."""
    if _verified_dimension_cell_face(runtime_catalog, official_print_id) is None:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "公式カード情報に由来するディメンジョン・セル面の本人性を検証できません",
            SOURCE,
        )
    return RuleDecision(
        DecisionStatus.ILLEGAL,
        "総合ゲームルール823.1bにより、ディメンジョン・セル単独では実行できません",
        SOURCE,
    )


def project_verified_dimension_cell_characteristics(
    *,
    runtime_catalog,
    official_print_id: str,
) -> tuple[RuleDecision, DimensionCellCharacteristics | None]:
    """823.1b: verified Cell has no name/tribes and has cost 0 for cost references."""
    if _verified_dimension_cell_face(runtime_catalog, official_print_id) is None:
        return (
            RuleDecision(
                DecisionStatus.UNKNOWN,
                "公式カード情報に由来するディメンジョン・セル面の本人性を検証できません",
                SOURCE,
            ),
            None,
        )
    return (
        RuleDecision(
            DecisionStatus.LEGAL,
            "総合ゲームルール823.1bに基づき、セル面の名前なし・コスト0・種族なしを投影しました",
            SOURCE,
        ),
        DimensionCellCharacteristics(),
    )


def project_dimension_cell_characteristics(
    *,
    cell_face: CardFaceDefinition,
) -> tuple[RuleDecision, DimensionCellCharacteristics | None]:
    """Keep the projection unavailable until a trusted provenance boundary exists."""
    return (
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "公式カード情報に由来するディメンジョン・セル面の本人性を検証できません",
            SOURCE,
        ),
        None,
    )


@dataclass(frozen=True)
class DimensionComponent:
    """One required physical card, with explicitly verified official print IDs."""
    card_definition_id: str
    source_zone_id: str
    accepted_card_definition_ids: tuple[str, ...] = ()

    @property
    def accepted_ids(self) -> frozenset[str]:
        return frozenset((self.card_definition_id, *self.accepted_card_definition_ids))


@dataclass(frozen=True)
class DimensionAssemblyRecipe:
    """Card-specific facts transcribed and reviewed from official sources.

    The tuple preserves multiplicity: two identical component definitions may
    be required as two distinct physical card instances.
    """
    recipe_id: str
    components: tuple[DimensionComponent, ...]
    combined_card_definition_id: str
    combined_face_id: str
    effective_cost: int
    required_civilizations: tuple[str, ...]
    official_recipe_verified: bool = False
    source_reference: str | None = None

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not isinstance(self.recipe_id, str) or not self.recipe_id.strip():
            errors.append("recipe_id が空または不正です")
        if not isinstance(self.components, tuple) or not self.components:
            errors.append("合体構成カードが指定されていないか、不正な形式です")
        elif any(
            not isinstance(component, DimensionComponent)
            or not isinstance(component.card_definition_id, str)
            or not component.card_definition_id.strip()
            or not isinstance(component.source_zone_id, str)
            or not component.source_zone_id.strip()
            or not isinstance(component.accepted_card_definition_ids, tuple)
            or any(not isinstance(value, str) or not value.strip()
                   for value in component.accepted_card_definition_ids)
            or len(component.accepted_ids) != 1 + len(component.accepted_card_definition_ids)
            for component in self.components
        ):
            errors.append("構成カード定義・公式再録IDまたは指定ゾーンが不明です")
        if (not isinstance(self.combined_card_definition_id, str)
                or not self.combined_card_definition_id.strip()
                or not isinstance(self.combined_face_id, str)
                or not self.combined_face_id.strip()):
            errors.append("合体後カード定義または面が不明です")
        if (isinstance(self.effective_cost, bool) or not isinstance(self.effective_cost, int)
                or self.effective_cost < 0):
            errors.append("合体後コストが不正です")
        valid_civilizations = {"光", "水", "闇", "火", "自然"}
        if (not isinstance(self.required_civilizations, tuple)
                or any(not isinstance(c, str) or c not in valid_civilizations
                       for c in self.required_civilizations)):
            errors.append("必要文明が不明または不正です")
        elif len(self.required_civilizations) != len(set(self.required_civilizations)):
            errors.append("必要文明が重複しています")
        if (self.official_recipe_verified is not True
                or not isinstance(self.source_reference, str)
                or not self.source_reference.strip()):
            errors.append("カード個別の公式合体情報が検証されていません")
        return tuple(errors)


QUAON_GERDO_COMPONENT_PRINTINGS = (
    ("dm26rp4-SEC001", "久遠の本質の光芒", ("dm26rp4-SPR002",)),
    ("dm26rp4-SEC002", "久遠の本質の湧水", ("dm26rp4-SPR003",)),
    ("dm26rp4-SEC003", "久遠の本質の燎火", ("dm26rp4-SPR004",)),
    ("dm26rp4-SEC004", "久遠の本質の霊脈", ("dm26rp4-SPR005",)),
)
QUAON_GERDO_COMPONENT_DEFINITIONS = tuple(item[0] for item in QUAON_GERDO_COMPONENT_PRINTINGS)
QUAON_GERDO_COMBINED_DEFINITION = "dm26rp4-quaon-gerdo-combined"
QUAON_GERDO_COMBINED_FACE = "combined"
QUAON_GERDO_SOURCE = (
    "総合ゲームルールVer.1.55 823.2; 公式Q&A 49932・49933; "
    "公式カード情報 DM26RP4 SEC001-SEC004 / SPR002-SPR005"
)

def quaon_gerdo_assembly_recipe(graveyard_zone_id: str) -> DimensionAssemblyRecipe:
    """Return the specifically verified four-card Graveyard recipe for Quaon Gerdo.

    Each required named card accepts only its two explicitly verified official
    card-record IDs (base SEC printing and SPR alternate-art printing).
    Unlisted IDs are not guessed or normalized.
    """
    return DimensionAssemblyRecipe(
        recipe_id="dm26rp4-quaon-gerdo-graveyard-assembly",
        components=tuple(
            DimensionComponent(card_id, graveyard_zone_id, alternate_ids)
            for card_id, _name, alternate_ids in QUAON_GERDO_COMPONENT_PRINTINGS
        ),
        combined_card_definition_id=QUAON_GERDO_COMBINED_DEFINITION,
        combined_face_id=QUAON_GERDO_COMBINED_FACE,
        effective_cost=1,
        required_civilizations=("闇",),
        official_recipe_verified=True,
        source_reference=QUAON_GERDO_SOURCE,
    )


@dataclass(frozen=True)
class DimensionAssemblyPlan:
    decision: RuleDecision
    recipe_id: str | None = None
    component_instance_ids: tuple[str, ...] = ()
    combined_card_definition_id: str | None = None
    combined_face_id: str | None = None
    effective_cost: int | None = None
    required_civilizations: tuple[str, ...] = ()


def validate_quaon_gerdo_assembly(
    game_state,
    *,
    player_id: str,
    graveyard_zone_id: str,
    selected_instance_ids: tuple[str, ...],
) -> DimensionAssemblyPlan:
    """Verify the official four-card recipe is present in its owner's Graveyard.

    This produces only a preflight plan. It does not pay the one Dark mana,
    create the combined permanent, move component cards, or resolve abilities.
    """
    def stop(status: DecisionStatus, reason: str) -> DimensionAssemblyPlan:
        return DimensionAssemblyPlan(RuleDecision(status, reason, SOURCE))

    if not isinstance(player_id, str) or not player_id.strip():
        return stop(DecisionStatus.UNKNOWN, "実行プレイヤーを確認できません")
    if not isinstance(graveyard_zone_id, str) or not graveyard_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "墓地ゾーンを確認できません")
    if not _has_valid_game_state(game_state):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態が不正または構造検査に失敗しました")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    graveyard = zones.get(graveyard_zone_id)
    if graveyard is None:
        return stop(DecisionStatus.UNKNOWN, "指定された墓地ゾーンが存在しません")
    if graveyard.kind is not ZoneKind.GRAVEYARD:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンが公式の墓地であると確認できません")
    if graveyard.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "合体素材は自分の墓地にある必要があります")
    recipe = quaon_gerdo_assembly_recipe(graveyard_zone_id)
    return validate_dimension_assembly(
        game_state,
        recipe=recipe,
        selected_instance_ids=selected_instance_ids,
        zone_requirements_checked=True,
        combined_definition_checked=True,
    )


@dataclass(frozen=True)
class DimensionCompositionResult:
    decision: RuleDecision
    game_state: object


def register_quaon_gerdo_composition(
    game_state,
    *,
    player_id: str,
    composition_id: str,
    battle_zone_id: str,
    component_instance_ids: tuple[str, ...],
    summon_completed: bool,
    combined_face_checked: bool,
    controller_verified: bool,
    battle_zone_identity_checked: bool,
) -> DimensionCompositionResult:
    """Register the four physical cards as one observed Dimension Super Creature.

    This is a post-summon state-registration step only. It does not summon,
    move cards, pay mana, or independently verify the caller's completion facts.
    """
    def stop(status: DecisionStatus, reason: str) -> DimensionCompositionResult:
        return DimensionCompositionResult(RuleDecision(status, reason, SOURCE), game_state)

    confirmation_flags = (
        summon_completed, combined_face_checked, controller_verified,
        battle_zone_identity_checked,
    )
    if any(type(flag) is not bool for flag in confirmation_flags):
        return stop(DecisionStatus.UNKNOWN, "召喚完了・カード面・コントローラー・ゾーン確認フラグが不正です")
    if not summon_completed:
        return stop(DecisionStatus.ILLEGAL, "合体召喚の完了が確認されていません")
    if not combined_face_checked:
        return stop(DecisionStatus.UNKNOWN, "合体後の公式カード面を確認できていません")
    if not controller_verified:
        return stop(DecisionStatus.UNKNOWN, "合体クリーチャーのコントローラーを確認できていません")
    if not battle_zone_identity_checked:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンがバトルゾーンであることを確認できていません")
    if (not isinstance(player_id, str) or not player_id.strip()
            or not isinstance(composition_id, str) or not composition_id.strip()
            or not isinstance(battle_zone_id, str) or not battle_zone_id.strip()):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・構成ID・バトルゾーンを特定できません")
    if (not isinstance(component_instance_ids, tuple)
            or len(component_instance_ids) != 4
            or any(not isinstance(value, str) or not value.strip()
                   for value in component_instance_ids)
            or len(set(component_instance_ids)) != 4):
        return stop(DecisionStatus.ILLEGAL, "合体構成には異なる物理カード4枚が必要です")
    if not _has_valid_game_state(game_state):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態が不正または構造検査に失敗しました")
    if any(player.player_id == player_id for player in game_state.players) is False:
        return stop(DecisionStatus.UNKNOWN, "プレイヤーがゲーム状態に存在しません")
    battle_zone = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle_zone is None or battle_zone.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンが公式のバトルゾーンであると確認できません")
    if any(item.composition_id == composition_id for item in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "構成IDが既に登録されています")
    if any(set(component_instance_ids) & set(item.component_instance_ids)
           for item in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "構成カードが別の複数カード構成に含まれています")

    plan = validate_dimension_assembly(
        game_state,
        recipe=quaon_gerdo_assembly_recipe(battle_zone_id),
        selected_instance_ids=component_instance_ids,
        zone_requirements_checked=True,
        combined_definition_checked=True,
    )
    if plan.decision.status is not DecisionStatus.LEGAL:
        return DimensionCompositionResult(plan.decision, game_state)

    composition = CardComposition(
        composition_id=composition_id,
        structure_kind="dimension_super_creature",
        component_instance_ids=tuple(component_instance_ids),
        effective_face_id=QUAON_GERDO_COMBINED_FACE,
        controller_id=player_id,
    )
    updated = replace(
        game_state,
        compositions=game_state.compositions + (composition,),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "構成登録後のゲーム状態が不整合です")
    return DimensionCompositionResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "召喚完了済みの4枚を1体のディメンジョン・スーパー・クリーチャー構成として登録しました。これは召喚処理そのものではありません",
            SOURCE,
        ),
        updated,
    )



@dataclass(frozen=True)
class QuaonGerdoSummonResult:
    decision: RuleDecision
    game_state: object
    paid_mana_card_ids: tuple[str, ...] = ()
    composition_id: str | None = None
    entered_card_instance_ids: tuple[str, ...] = ()
    battle_zone_entry_event: object | None = None


def execute_quaon_gerdo_assembly(
    game_state,
    *,
    player_id: str,
    composition_id: str,
    graveyard_zone_id: str,
    mana_zone_id: str,
    battle_zone_id: str,
    selected_component_instance_ids: tuple[str, ...],
    mana_sources: tuple,
    selected_mana_card_ids: tuple[str, ...],
    assigned_civilizations: tuple[tuple[str, str], ...],
    effective_cost: int,
    cost_modifiers_checked: bool,
    payment_effects_checked: bool,
    summon_legality_checked: bool,
    summon_permitted: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
    combined_face_checked: bool,
    controller_verified: bool,
    enters_tapped_checked: bool,
    enters_tapped: bool,
) -> QuaonGerdoSummonResult:
    """Atomically pay for and place the four verified components as one Element.

    This commits only the cost payment and battle-zone entry. The caller must
    continue with the normal battle-zone-entry trigger queue and complete SBA
    cycle; this function does not claim those later windows have resolved.
    """
    from .mana_payment import ManaSourceFacts, pay_mana_cost
    from .battle_zone_entry_triggers import BattleZoneEntryEvent

    source = SOURCE + " / 公式カード情報《境界主クゥオーン・ゲルド》"

    def stop(status: DecisionStatus, reason: str) -> QuaonGerdoSummonResult:
        return QuaonGerdoSummonResult(
            RuleDecision(status, reason, source), game_state
        )

    flags = (
        cost_modifiers_checked, payment_effects_checked,
        summon_legality_checked, summon_permitted,
        replacement_effects_checked, no_replacement_applies,
        combined_face_checked, controller_verified,
        enters_tapped_checked, enters_tapped,
    )
    if any(type(flag) is not bool for flag in flags):
        return stop(DecisionStatus.UNKNOWN, "コスト・召喚可否・置換・合体面・コントローラー・タップ状態の確認値が不正です")
    if not cost_modifiers_checked or not payment_effects_checked:
        return stop(DecisionStatus.UNKNOWN, "コスト変更またはマナ支払いに関係する効果の確認が未完了です")
    if not summon_legality_checked:
        return stop(DecisionStatus.UNKNOWN, "召喚制限・召喚可否の確認が未完了です")
    if not summon_permitted:
        return stop(DecisionStatus.ILLEGAL, "現在の状態では境界主クゥオーン・ゲルドを召喚できません")
    if not replacement_effects_checked or not no_replacement_applies:
        return stop(DecisionStatus.UNKNOWN, "召喚時の置換効果を完全に確認できていないため、状態を変更せず停止します")
    if not combined_face_checked or not controller_verified:
        return stop(DecisionStatus.UNKNOWN, "合体後の公式カード面またはコントローラーが未確認です")
    if not enters_tapped_checked:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンに出る際のタップ状態が未確認です")
    if (not isinstance(game_state, GameState)
            or game_state.validate_structure()):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, composition_id, graveyard_zone_id, mana_zone_id, battle_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・構成ID・ゾーンIDを特定できません")
    if len({graveyard_zone_id, mana_zone_id, battle_zone_id}) != 3:
        return stop(DecisionStatus.UNKNOWN, "墓地・マナゾーン・バトルゾーンのIDが重複しています")
    if isinstance(effective_cost, bool) or not isinstance(effective_cost, int) or effective_cost < 0:
        return stop(DecisionStatus.UNKNOWN, "適用後のマナコストが不正です")
    if not isinstance(mana_sources, tuple) or any(
        not isinstance(item, ManaSourceFacts)
        or not isinstance(item.card_instance_id, str) or not item.card_instance_id.strip()
        or not isinstance(item.civilizations, tuple)
        or any(not isinstance(civ, str) or civ not in {"光", "水", "闇", "火", "自然"}
               for civ in item.civilizations)
        or type(item.tapped) is not bool
        or isinstance(item.mana_value, bool) or not isinstance(item.mana_value, int)
        for item in mana_sources
    ):
        return stop(DecisionStatus.UNKNOWN, "マナ供給源の文明・タップ・マナ数情報を確認できません")
    if (not isinstance(selected_mana_card_ids, tuple)
            or any(not isinstance(value, str) or not value.strip()
                   for value in selected_mana_card_ids)):
        return stop(DecisionStatus.UNKNOWN, "支払いに使用するマナカードIDが不正です")
    if (not isinstance(assigned_civilizations, tuple)
            or any(not isinstance(item, tuple) or len(item) != 2
                   or any(not isinstance(value, str) or not value.strip()
                          for value in item)
                   for item in assigned_civilizations)):
        return stop(DecisionStatus.UNKNOWN, "マナカードへの文明割り当てが不正です")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    graveyard = zones.get(graveyard_zone_id)
    mana = zones.get(mana_zone_id)
    battle = zones.get(battle_zone_id)
    if graveyard is None or mana is None or battle is None:
        return stop(DecisionStatus.UNKNOWN, "墓地・マナゾーン・バトルゾーンを特定できません")
    if (graveyard.kind is not ZoneKind.GRAVEYARD
            or mana.kind is not ZoneKind.MANA
            or battle.kind is not ZoneKind.BATTLE):
        return stop(DecisionStatus.UNKNOWN, "墓地・マナゾーン・バトルゾーンの公式種別が一致しません")
    if graveyard.owner_id != player_id or mana.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "自分の墓地と自分のマナゾーンを使用する必要があります")
    if any(item.composition_id == composition_id for item in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "指定した合体構成IDは既に使用されています")
    if not isinstance(selected_component_instance_ids, tuple):
        return stop(DecisionStatus.UNKNOWN, "合体素材の物理カードIDが不正です")

    plan = validate_quaon_gerdo_assembly(
        game_state,
        player_id=player_id,
        graveyard_zone_id=graveyard_zone_id,
        selected_instance_ids=selected_component_instance_ids,
    )
    if plan.decision.status is not DecisionStatus.LEGAL:
        return stop(plan.decision.status, plan.decision.reason)
    if any(set(selected_component_instance_ids) & set(item.component_instance_ids)
           for item in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "合体素材が既存の複数カード構成に含まれています")

    paid = pay_mana_cost(
        game_state,
        player_id=player_id,
        mana_zone_id=mana_zone_id,
        required_civilizations=("闇",),
        effective_cost=effective_cost,
        sources=mana_sources,
        selected_card_ids=selected_mana_card_ids,
        assigned_civilizations=assigned_civilizations,
        payment_effects_checked=True,
    )
    if paid.decision.status is not DecisionStatus.LEGAL:
        return stop(paid.decision.status, paid.decision.reason)

    paid_zones = {zone.zone_id: zone for zone in paid.game_state.zones}
    paid_graveyard = paid_zones.get(graveyard_zone_id)
    paid_battle = paid_zones.get(battle_zone_id)
    if paid_graveyard is None or paid_battle is None:
        return stop(DecisionStatus.UNKNOWN, "支払い後に墓地またはバトルゾーンを確認できません")
    selected = set(selected_component_instance_ids)
    cards_after_payment = {
        card.instance_id: card for card in paid_graveyard.cards
    }
    if not selected.issubset(cards_after_payment):
        return stop(DecisionStatus.UNKNOWN, "支払い後に4枚すべての合体素材を再確認できません")
    # Keep the physical zone order aligned with the composition's declared
    # component order. Selection order is the stable order used by all
    # composition-aware rules helpers.
    moving_cards = tuple(
        replace(cards_after_payment[instance_id], tapped=enters_tapped)
        for instance_id in selected_component_instance_ids
    )

    new_graveyard = replace(
        paid_graveyard,
        cards=tuple(card for card in paid_graveyard.cards if card.instance_id not in selected),
    )
    new_battle = replace(
        paid_battle,
        cards=paid_battle.cards + moving_cards,
    )
    composition = CardComposition(
        composition_id=composition_id,
        structure_kind="dimension_super_creature",
        component_instance_ids=tuple(selected_component_instance_ids),
        effective_face_id=QUAON_GERDO_COMBINED_FACE,
        controller_id=player_id,
    )
    new_zones = tuple(
        new_graveyard if zone.zone_id == graveyard_zone_id else
        new_battle if zone.zone_id == battle_zone_id else zone
        for zone in paid.game_state.zones
    )
    updated = replace(
        paid.game_state,
        zones=new_zones,
        compositions=paid.game_state.compositions + (composition,),
        revision=paid.game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "合体召喚の状態更新後に構造不整合が検出されました。支払いを含め全変更を取り消しました")
    return QuaonGerdoSummonResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "闇文明を含む指定コストを支払い、4枚をバトルゾーンへ同時に移動して1体のディメンジョン・スーパー・クリーチャーとして登録しました。出た時の誘発能力と状況起因処理は次の処理段階です",
            source,
        ),
        updated,
        paid.paid_card_ids,
        composition_id,
        tuple(selected_component_instance_ids),
        BattleZoneEntryEvent(
            event_id=f"dimension-entry:{composition_id}:{updated.revision}",
            entered_card_instance_ids=tuple(selected_component_instance_ids),
            battle_zone_id=battle_zone_id,
            movement_verified=True,
        ),
    )


@dataclass(frozen=True)
class QuaonGerdoLeaveReplacementPlan:
    decision: RuleDecision
    composition_id: str | None = None
    event_kind: str | None = None
    graveyard_card_instance_ids: tuple[str, ...] = ()
    deck_zone_id: str | None = None
    battle_zone_id: str | None = None
    graveyard_zone_id: str | None = None
    state_revision: int | None = None


def plan_quaon_gerdo_leave_replacement(
    game_state,
    *,
    player_id: str,
    composition_id: str,
    battle_zone_id: str,
    event_kind: str,
    graveyard_zone_id: str,
    deck_zone_id: str,
    selected_graveyard_instance_ids: tuple[str, ...],
    leave_or_loss_event_confirmed: bool,
    printed_replacement_ability_checked: bool,
    battle_zone_identity_checked: bool,
    graveyard_zone_identity_checked: bool,
    deck_zone_identity_checked: bool,
    whole_element_departure_verified: bool = False,
) -> QuaonGerdoLeaveReplacementPlan:
    """Preflight the printed optional four-card shuffle-bottom replacement.

    The card text allows its controller to put four cards from their Graveyard
    on the bottom of their deck, shuffled, instead of the creature leaving or
    that player losing. The resulting plan is bound to this exact state revision
    and can be committed by apply_quaon_gerdo_leave_replacement.
    """
    source = SOURCE + " / 公式カード記載《境界主クゥオーン・ゲルド》離脱・敗北置換能力"

    def stop(status: DecisionStatus, reason: str) -> QuaonGerdoLeaveReplacementPlan:
        return QuaonGerdoLeaveReplacementPlan(RuleDecision(status, reason, source))

    confirmation_flags = (
        leave_or_loss_event_confirmed, printed_replacement_ability_checked,
        battle_zone_identity_checked, graveyard_zone_identity_checked,
        deck_zone_identity_checked, whole_element_departure_verified,
    )
    if any(type(flag) is not bool for flag in confirmation_flags):
        return stop(DecisionStatus.UNKNOWN, "イベント・能力・各ゾーンの確認フラグが不正です")
    if not isinstance(event_kind, str):
        return stop(DecisionStatus.UNKNOWN, "置換能力が適用されるイベント種別を確認できません")
    if not leave_or_loss_event_confirmed:
        return stop(DecisionStatus.UNKNOWN, "離脱または敗北イベントが確認されていません")
    if not printed_replacement_ability_checked:
        return stop(DecisionStatus.UNKNOWN, "カード個別の置換能力が確認されていません")
    if not (
        battle_zone_identity_checked
        and graveyard_zone_identity_checked
        and deck_zone_identity_checked
    ):
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・墓地・山札の各ゾーン種別が確認されていません")
    if event_kind not in ("leave_battle_zone", "player_loses_game"):
        return stop(DecisionStatus.UNKNOWN, "置換能力が適用されるイベント種別を確認できません")
    if event_kind == "leave_battle_zone" and not whole_element_departure_verified:
        return stop(DecisionStatus.UNKNOWN, "クリーチャー全体の離脱イベントであることが確認できません。構成カード1枚の選択をクリーチャー全体の離脱として扱いません")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, composition_id, battle_zone_id, graveyard_zone_id, deck_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・構成・ゾーンを特定できません")
    if not _has_valid_game_state(game_state):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態が不正または構造検査に失敗しました")

    composition = next(
        (item for item in game_state.compositions if item.composition_id == composition_id),
        None,
    )
    if composition is None or composition.structure_kind != "dimension_super_creature":
        return stop(DecisionStatus.UNKNOWN, "対象のディメンジョン合体構成を確認できません")
    if composition.controller_id != player_id:
        return stop(DecisionStatus.UNKNOWN, "置換能力を使うプレイヤーとクリーチャーのコントローラーが一致しません")
    if len(composition.component_instance_ids) != 4:
        return stop(DecisionStatus.UNKNOWN, "合体構成が公式の4枚構成と一致しません")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    battle = zones.get(battle_zone_id)
    graveyard = zones.get(graveyard_zone_id)
    deck = zones.get(deck_zone_id)
    if battle is None or graveyard is None or deck is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・墓地・山札を確認できません")
    if len({battle_zone_id, graveyard_zone_id, deck_zone_id}) != 3:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・墓地・山札のゾーンIDが重複しています")
    if (battle.kind is not ZoneKind.BATTLE
            or graveyard.kind is not ZoneKind.GRAVEYARD
            or deck.kind is not ZoneKind.DECK):
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・墓地・山札の公式ゾーン種別を確認できません")
    if graveyard.owner_id != player_id or deck.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "自分の墓地と自分の山札を指定する必要があります")
    battle_ids = {card.instance_id for card in battle.cards}
    if not set(composition.component_instance_ids).issubset(battle_ids):
        return stop(DecisionStatus.UNKNOWN, "合体クリーチャーの全構成カードがバトルゾーンにありません")

    if (not isinstance(selected_graveyard_instance_ids, tuple)
            or len(selected_graveyard_instance_ids) != 4
            or any(not isinstance(value, str) or not value.strip()
                   for value in selected_graveyard_instance_ids)
            or len(set(selected_graveyard_instance_ids)) != 4):
        return stop(DecisionStatus.ILLEGAL, "置換能力には墓地の異なるカード4枚を選ぶ必要があります")
    graveyard_ids = {card.instance_id for card in graveyard.cards}
    if not set(selected_graveyard_instance_ids).issubset(graveyard_ids):
        return stop(DecisionStatus.ILLEGAL, "選択した4枚すべてが自分の墓地にありません")

    return QuaonGerdoLeaveReplacementPlan(
        RuleDecision(
            DecisionStatus.LEGAL,
            "公式記載の4枚墓地シャッフル・山札下送り置換の事前検証が完了しました",
            source,
        ),
        composition_id,
        event_kind,
        tuple(selected_graveyard_instance_ids),
        deck_zone_id,
        battle_zone_id,
        graveyard_zone_id,
        game_state.revision,
    )


def validate_dimension_assembly(
    game_state,
    *,
    recipe: DimensionAssemblyRecipe,
    selected_instance_ids: tuple[str, ...],
    zone_requirements_checked: bool,
    combined_definition_checked: bool,
) -> DimensionAssemblyPlan:
    """Return a plan only; no card or zone is mutated by this function."""
    def stop(status: DecisionStatus, reason: str) -> DimensionAssemblyPlan:
        return DimensionAssemblyPlan(RuleDecision(status, reason, SOURCE))

    if (type(zone_requirements_checked) is not bool
            or type(combined_definition_checked) is not bool):
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンまたは合体後カード定義の確認フラグが不正です")
    if not zone_requirements_checked or not combined_definition_checked:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンまたは合体後カード定義の確認が未完了です")
    if not isinstance(recipe, DimensionAssemblyRecipe):
        return stop(DecisionStatus.UNKNOWN, "公式合体レシピのデータ形式を確認できません")
    if (not isinstance(recipe.components, tuple)
            or any(not isinstance(component, DimensionComponent)
                   for component in recipe.components)):
        return stop(DecisionStatus.UNKNOWN, "公式合体レシピの構成データが不正です")
    if recipe.validate():
        return stop(DecisionStatus.UNKNOWN, "公式合体レシピが不完全または未検証です")
    if not _has_valid_game_state(game_state):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態が不正または構造検査に失敗しました")
    if (not isinstance(selected_instance_ids, tuple)
            or not selected_instance_ids
            or any(not isinstance(value, str) or not value.strip()
                   for value in selected_instance_ids)):
        return stop(DecisionStatus.UNKNOWN, "選択した物理カードIDが空または不正です")
    if len(selected_instance_ids) != len(set(selected_instance_ids)):
        return stop(DecisionStatus.UNKNOWN, "選択した物理カードIDが重複しています")
    if len(selected_instance_ids) != len(recipe.components):
        return stop(DecisionStatus.ILLEGAL, "選択した構成カード枚数が公式レシピと一致しません")

    locations = {}
    cards = {}
    for zone in game_state.zones:
        for card in zone.cards:
            locations[card.instance_id] = zone.zone_id
            cards[card.instance_id] = card
    if any(instance_id not in cards for instance_id in selected_instance_ids):
        return stop(DecisionStatus.ILLEGAL, "選択したカードがゲーム状態に存在しません")
    selected_zones = {locations[instance_id] for instance_id in selected_instance_ids}
    zone_kinds = {zone.zone_id: zone.kind for zone in game_state.zones}
    if any(zone_kinds.get(zone_id) is None for zone_id in selected_zones):
        return stop(DecisionStatus.UNKNOWN, "構成カードの所在ゾーン種別が未確認です")

    # Match each selected physical card to exactly one verified component slot.
    # This supports official alternate-art IDs without treating arbitrary IDs as aliases.
    candidate_slots = []
    for instance_id in selected_instance_ids:
        card = cards[instance_id]
        candidate_slots.append(tuple(
            index for index, component in enumerate(recipe.components)
            if card.card_definition_id in component.accepted_ids
            and locations[instance_id] == component.source_zone_id
        ))
    if any(not candidates for candidates in candidate_slots):
        return stop(DecisionStatus.ILLEGAL, "構成カードまたは指定ゾーンが公式合体レシピと一致しません")

    order = sorted(range(len(selected_instance_ids)), key=lambda index: len(candidate_slots[index]))
    assigned_slots: set[int] = set()

    def assign(index: int) -> bool:
        if index == len(order):
            return True
        card_index = order[index]
        for slot in candidate_slots[card_index]:
            if slot in assigned_slots:
                continue
            assigned_slots.add(slot)
            if assign(index + 1):
                return True
            assigned_slots.remove(slot)
        return False

    if not assign(0):
        return stop(DecisionStatus.ILLEGAL, "同じ構成カード種類の重複または必要カード不足です")

    return DimensionAssemblyPlan(
        RuleDecision(DecisionStatus.LEGAL, "公式確認済みレシピと構成カード・ゾーンが一致しました。これは合体実行許可ではなく事前検証結果です", SOURCE),
        recipe.recipe_id,
        tuple(selected_instance_ids),
        recipe.combined_card_definition_id,
        recipe.combined_face_id,
        recipe.effective_cost,
        recipe.required_civilizations,
    )



@dataclass(frozen=True)
class QuaonGerdoEffectiveAbilityResult:
    """Abilities discovered from the verified combined-face catalog record."""
    abilities: tuple[AbilityDefinition, ...]
    decision: RuleDecision


def discover_quaon_gerdo_effective_triggered_abilities(
    game_state,
    *,
    catalog: CardCatalog,
    composition_id: str,
    battle_zone_id: str,
) -> QuaonGerdoEffectiveAbilityResult:
    """Resolve the one effective face for a live Quaon Gerdo composition.

    This is deliberately catalog- and state-specific. It verifies that the
    four official physical component printings form one registered Element
    in the stated Battle Zone, then delegates face-local ability discovery.
    It does not infer trigger conditions, ability activity, or event matches.
    """
    from .battle_zone_entry_triggers import discover_effective_face_triggered_abilities

    source = QUAON_GERDO_SOURCE + " / 総合ゲームルール Ver.1.55 823.2a / 603.5a"

    def stop(reason: str) -> QuaonGerdoEffectiveAbilityResult:
        return QuaonGerdoEffectiveAbilityResult(
            (), RuleDecision(DecisionStatus.UNKNOWN, reason, source)
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("ゲーム状態の構造を検証できません")
    if not isinstance(catalog, CardCatalog) or not isinstance(catalog.definitions, tuple):
        return stop("公式カード定義カタログを検証できません")
    if not all(isinstance(value, str) and value.strip()
               for value in (composition_id, battle_zone_id)):
        return stop("構成IDまたはバトルゾーンIDが不正です")

    compositions = tuple(
        item for item in game_state.compositions
        if item.composition_id == composition_id
    )
    if len(compositions) != 1:
        return stop("対象の合体構成が一意に存在しません")
    composition = compositions[0]
    if (
        composition.structure_kind != "dimension_super_creature"
        or composition.effective_face_id != QUAON_GERDO_COMBINED_FACE
        or composition.controller_id is None
        or len(composition.component_instance_ids) != 4
        or len(set(composition.component_instance_ids)) != 4
    ):
        return stop("境界主クゥオーン・ゲルドの合体構成として確認できません")

    zones = tuple(zone for zone in game_state.zones if zone.zone_id == battle_zone_id)
    if len(zones) != 1 or zones[0].kind is not ZoneKind.BATTLE:
        return stop("指定されたバトルゾーンを確認できません")
    cards_by_id = {
        card.instance_id: card
        for zone in game_state.zones
        for card in zone.cards
    }
    component_cards = tuple(
        cards_by_id.get(instance_id)
        for instance_id in composition.component_instance_ids
    )
    if any(card is None for card in component_cards):
        return stop("合体を構成する物理カードが存在しません")
    battle_ids = {card.instance_id for card in zones[0].cards}
    if not set(composition.component_instance_ids).issubset(battle_ids):
        return stop("合体構成の全物理カードがバトルゾーンにありません")
    accepted_component_ids = set(QUAON_GERDO_COMPONENT_DEFINITIONS)
    accepted_component_ids.update(
        alternate for _base, _name, alternates in QUAON_GERDO_COMPONENT_PRINTINGS
        for alternate in alternates
    )
    actual_component_definitions = tuple(
        card.card_definition_id for card in component_cards
    )
    expected_component_definitions = set(QUAON_GERDO_COMPONENT_DEFINITIONS)
    expected_component_definitions.update(
        alternate for _base, _name, alternates in QUAON_GERDO_COMPONENT_PRINTINGS
        for alternate in alternates
    )
    # Each of the four official component families must occur exactly once.
    # Alternate-art printings map to their corresponding family, not a fifth type.
    family_by_printing = {
        printing_id: base_id
        for base_id, _name, alternates in QUAON_GERDO_COMPONENT_PRINTINGS
        for printing_id in (base_id, *alternates)
    }
    actual_families = tuple(
        family_by_printing.get(printing_id)
        for printing_id in actual_component_definitions
    )
    if (
        any(printing_id not in expected_component_definitions
            for printing_id in actual_component_definitions)
        or len(set(actual_families)) != 4
        or set(actual_families) != set(QUAON_GERDO_COMPONENT_DEFINITIONS)
    ):
        return stop("合体素材は公式指定の4種類を1枚ずつ満たしていません")

    definitions = tuple(
        item for item in catalog.definitions
        if isinstance(item, CardDefinition)
        and item.card_definition_id == QUAON_GERDO_COMBINED_DEFINITION
    )
    if len(definitions) != 1 or catalog.validate_instances(()) :
        return stop("合体後カードの公式カタログ定義が一意かつ有効ではありません")
    definition = definitions[0]
    if definition.validate():
        return stop("合体後カード定義の検証に失敗しました")

    discovered = discover_effective_face_triggered_abilities(
        card_definition=definition,
        effective_face_id=QUAON_GERDO_COMBINED_FACE,
    )
    if discovered.decision.status is not DecisionStatus.LEGAL:
        return stop(discovered.decision.reason)
    return QuaonGerdoEffectiveAbilityResult(
        discovered.abilities,
        RuleDecision(
            DecisionStatus.LEGAL,
            f"検証済みの1体の合体エレメントから誘発型能力を{len(discovered.abilities)}件抽出しました。条件判定・待機登録は未実施です",
            source,
        ),
    )


@dataclass(frozen=True)
class QuaonGerdoLeaveReplacementResult:
    decision: RuleDecision
    game_state: GameState
    event_replaced: bool = False
    shuffled_card_instance_ids: tuple[str, ...] = ()


def apply_quaon_gerdo_leave_replacement(
    game_state,
    *,
    plan: QuaonGerdoLeaveReplacementPlan,
) -> QuaonGerdoLeaveReplacementResult:
    """Atomically shuffle four own-Graveyard cards to deck bottom and replace the event."""
    source = SOURCE + " / 公式カード記載《境界主クゥオーン・ゲルド》置換能力"

    def stop(reason: str) -> QuaonGerdoLeaveReplacementResult:
        return QuaonGerdoLeaveReplacementResult(
            RuleDecision(DecisionStatus.UNKNOWN, reason, source), game_state
        )

    if not isinstance(plan, QuaonGerdoLeaveReplacementPlan):
        return stop("置換能力の事前検証プランを確認できません")
    if plan.decision.status is not DecisionStatus.LEGAL:
        return stop("合法と確認された置換能力プランではありません")
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("ゲーム状態の構造検査に失敗しました")
    if (
        isinstance(plan.state_revision, bool)
        or not isinstance(plan.state_revision, int)
        or plan.state_revision != game_state.revision
    ):
        return stop("置換能力プラン作成後にゲーム状態が変化しています")
    if not all(isinstance(value, str) and value.strip() for value in (
        plan.composition_id, plan.battle_zone_id,
        plan.graveyard_zone_id, plan.deck_zone_id,
    )):
        return stop("置換対象の構成またはゾーンを特定できません")
    if plan.event_kind not in ("leave_battle_zone", "player_loses_game"):
        return stop("置換対象イベントの種類が不正です")
    if (
        not isinstance(plan.graveyard_card_instance_ids, tuple)
        or len(plan.graveyard_card_instance_ids) != 4
        or any(not isinstance(value, str) or not value.strip()
               for value in plan.graveyard_card_instance_ids)
        or len(set(plan.graveyard_card_instance_ids)) != 4
    ):
        return stop("置換に使用する墓地カード4枚を確認できません")

    compositions = tuple(
        item for item in game_state.compositions
        if item.composition_id == plan.composition_id
    )
    if len(compositions) != 1:
        return stop("置換対象の合体構成が一意に存在しません")
    composition = compositions[0]
    if (
        composition.structure_kind != "dimension_super_creature"
        or composition.effective_face_id != QUAON_GERDO_COMBINED_FACE
        or composition.controller_id is None
        or len(composition.component_instance_ids) != 4
        or len(set(composition.component_instance_ids)) != 4
    ):
        return stop("置換対象が有効なクゥオーン・ゲルド構成ではありません")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    battle = zones.get(plan.battle_zone_id)
    graveyard = zones.get(plan.graveyard_zone_id)
    deck = zones.get(plan.deck_zone_id)
    if (
        battle is None or graveyard is None or deck is None
        or battle.kind is not ZoneKind.BATTLE
        or graveyard.kind is not ZoneKind.GRAVEYARD
        or deck.kind is not ZoneKind.DECK
    ):
        return stop("置換に必要なバトルゾーン・墓地・山札を確認できません")
    controller_id = composition.controller_id
    if graveyard.owner_id != controller_id or deck.owner_id != controller_id:
        return stop("合体クリーチャーのコントローラー自身の墓地と山札ではありません")
    battle_ids = {card.instance_id for card in battle.cards}
    if not set(composition.component_instance_ids).issubset(battle_ids):
        return stop("置換適用前に合体クリーチャーの全構成カードがバトルゾーンにありません")
    graveyard_by_id = {card.instance_id: card for card in graveyard.cards}
    if not set(plan.graveyard_card_instance_ids).issubset(graveyard_by_id):
        return stop("置換に選んだ4枚が現在も自分の墓地に存在することを確認できません")

    shuffled_ids = list(plan.graveyard_card_instance_ids)
    SystemRandom().shuffle(shuffled_ids)
    shuffled_cards = tuple(graveyard_by_id[item] for item in shuffled_ids)
    selected = set(shuffled_ids)
    updated_graveyard = replace(
        graveyard,
        cards=tuple(card for card in graveyard.cards if card.instance_id not in selected),
    )
    updated_deck = replace(deck, cards=deck.cards + shuffled_cards)
    updated_zones = tuple(
        updated_graveyard if zone.zone_id == plan.graveyard_zone_id else
        updated_deck if zone.zone_id == plan.deck_zone_id else zone
        for zone in game_state.zones
    )
    updated = replace(
        game_state,
        zones=updated_zones,
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop("置換適用後のゲーム状態が不整合です。全変更を取り消しました")
    return QuaonGerdoLeaveReplacementResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "墓地の異なる4枚をランダムな順序にシャッフルして山札の下へ置き、離脱または敗北イベントを置換しました",
            source,
        ),
        updated,
        True,
        tuple(shuffled_ids),
    )



def evaluate_dimension_cell_instance_standalone_execution(
    game_state,
    instance_id: str,
    *,
    runtime_catalog,
    zone_id: str | None = None,
) -> RuleDecision:
    """Apply 823.1b to an actual game-state card, not a caller-supplied face.

    The physical instance must resolve to one exact printing in the live
    runtime catalog. The helper then verifies that printing's Cell face
    before returning ILLEGAL. Unknown or unreviewed instances remain UNKNOWN.
    """
    from ..game.dimension_card_characteristics import (
        project_dimension_card_instance_in_zone,
    )

    projected = project_dimension_card_instance_in_zone(
        game_state,
        instance_id,
        runtime_catalog=runtime_catalog,
        zone_id=zone_id,
    )
    if projected is None:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "ゲーム状態内の物理カードと公式ディメンジョン・セル面を一意に照合できません",
            SOURCE,
        )
    from ..game.state import GameState
    if not isinstance(game_state, GameState):
        return RuleDecision(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません", SOURCE)
    card = next(
        card
        for zone in game_state.zones
        for card in zone.cards
        if card.instance_id == instance_id
    )
    return evaluate_verified_dimension_cell_standalone_execution(
        runtime_catalog=runtime_catalog,
        official_print_id=card.card_definition_id,
    )


def project_dimension_cell_instance_characteristics(
    game_state,
    instance_id: str,
    *,
    runtime_catalog,
    zone_id: str | None = None,
) -> tuple[RuleDecision, DimensionCellCharacteristics | None]:
    """Apply 823.1b characteristics to an exact live physical card instance."""
    from ..game.dimension_card_characteristics import (
        project_dimension_card_instance_in_zone,
    )

    projected = project_dimension_card_instance_in_zone(
        game_state,
        instance_id,
        runtime_catalog=runtime_catalog,
        zone_id=zone_id,
    )
    if projected is None:
        return (
            RuleDecision(
                DecisionStatus.UNKNOWN,
                "ゲーム状態内の物理カードと公式ディメンジョン・セル面を一意に照合できません",
                SOURCE,
            ),
            None,
        )
    from ..game.state import GameState
    if not isinstance(game_state, GameState):
        return (
            RuleDecision(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません", SOURCE),
            None,
        )
    card = next(
        card
        for zone in game_state.zones
        for card in zone.cards
        if card.instance_id == instance_id
    )
    return project_verified_dimension_cell_characteristics(
        runtime_catalog=runtime_catalog,
        official_print_id=card.card_definition_id,
    )
