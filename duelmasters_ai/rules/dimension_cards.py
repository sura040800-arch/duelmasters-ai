"""Fail-closed planning boundary for Dimension Card assembly (rules 823.1-823.2a).

This module validates only a fully verified, card-specific assembly recipe and
the observed source-zone locations. It does not pay costs, move cards, execute
the resulting card, or infer missing card text/rulings.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision
from ..game.card_definition import CardFaceDefinition

SOURCE = "総合ゲームルール Ver.1.55 823.1-823.2a"


DIMENSION_CELL = "ディメンジョン・セル"


def evaluate_dimension_cell_standalone_execution(
    *,
    cell_face: CardFaceDefinition,
) -> RuleDecision:
    """823.1b: a verified Dimension Cell cannot be executed by itself."""
    try:
        valid = (
            isinstance(cell_face, CardFaceDefinition)
            and isinstance(cell_face.card_types, tuple)
            and DIMENSION_CELL in cell_face.card_types
            and not cell_face.validate()
        )
    except (AttributeError, TypeError, ValueError):
        valid = False
    if not valid:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "ディメンジョン・セル面であることを確認できません",
            SOURCE,
        )
    return RuleDecision(
        DecisionStatus.ILLEGAL,
        "総合ルール823.1bにより、ディメンジョン・セル単独では実行できません",
        SOURCE,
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
        if not self.recipe_id.strip():
            errors.append("recipe_id が空です")
        if not self.components:
            errors.append("合体構成カードが指定されていません")
        if any(
            not c.card_definition_id.strip()
            or not c.source_zone_id.strip()
            or not isinstance(c.accepted_card_definition_ids, tuple)
            or any(not isinstance(value, str) or not value.strip()
                   for value in c.accepted_card_definition_ids)
            or len(c.accepted_ids) != 1 + len(c.accepted_card_definition_ids)
            for c in self.components
        ):
            errors.append("構成カード定義・公式再録IDまたは指定ゾーンが不明です")
        if not self.combined_card_definition_id.strip() or not self.combined_face_id.strip():
            errors.append("合体後カード定義または面が不明です")
        if (isinstance(self.effective_cost, bool) or not isinstance(self.effective_cost, int)
                or self.effective_cost < 0):
            errors.append("合体後コストが不正です")
        valid_civilizations = {"光", "水", "闇", "火", "自然"}
        if (not isinstance(self.required_civilizations, tuple)
                or any(c not in valid_civilizations for c in self.required_civilizations)):
            errors.append("必要文明が不明または不正です")
        elif len(self.required_civilizations) != len(set(self.required_civilizations)):
            errors.append("必要文明が重複しています")
        if not self.official_recipe_verified or not self.source_reference:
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
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しました")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    graveyard = zones.get(graveyard_zone_id)
    if graveyard is None:
        return stop(DecisionStatus.UNKNOWN, "指定された墓地ゾーンが存在しません")
    if graveyard.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "合体素材は自分の墓地にある必要があります")
    if any(card.owner_id != player_id for card in graveyard.cards):
        return stop(DecisionStatus.UNKNOWN, "墓地内カードの所有者情報が一致しません")

    recipe = quaon_gerdo_assembly_recipe(graveyard_zone_id)
    return validate_dimension_assembly(
        game_state,
        recipe=recipe,
        selected_instance_ids=selected_instance_ids,
        zone_requirements_checked=True,
        combined_definition_checked=True,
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

    if not zone_requirements_checked or not combined_definition_checked:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンまたは合体後カード定義の確認が未完了です")
    if recipe.validate():
        return stop(DecisionStatus.UNKNOWN, "公式合体レシピが不完全または未検証です")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しました")
    if not selected_instance_ids or len(selected_instance_ids) != len(set(selected_instance_ids)):
        return stop(DecisionStatus.UNKNOWN, "選択した物理カードIDが空または重複しています")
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
