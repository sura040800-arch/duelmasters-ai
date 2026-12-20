"""Rule-305 Dragheart Weapon attachment after a verified Dragheart entry."""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import GameState, WeaponAttachment
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 305.1-305.3; 807.4b"
WEAPON_TYPES = {"ウエポン", "ドラグハート・ウエポン"}

@dataclass(frozen=True)
class WeaponActionResult:
    decision: RuleDecision
    game_state: GameState


def attach_dragheart_weapon(game_state: GameState, *, card_catalog: CardCatalog, weapon_instance_id: str, host_instance_id: str, battle_zone_id: str, dragheart_entry_authorized: bool, host_is_creature_verified: bool) -> WeaponActionResult:
    """Record attachment only after entry and host are verified.

    This does not put a Dragheart into the battle zone, interpret the effect
    that brought it there, or resolve Dragonbreak/state-based actions.
    """
    def stop(status, reason):
        return WeaponActionResult(RuleDecision(status, reason, SOURCE), game_state)
    if not dragheart_entry_authorized:
        return stop(DecisionStatus.UNKNOWN, "ドラグハートをバトルゾーンに出す効果による出場を確認できていません")
    if not host_is_creature_verified:
        return stop(DecisionStatus.UNKNOWN, "装備先がクリーチャーであることを確認できていません")
    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    if not all(isinstance(v, str) and v.strip() for v in (weapon_instance_id, host_instance_id, battle_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "ウエポン・装備先・バトルゾーンを特定できません")
    if weapon_instance_id == host_instance_id:
        return stop(DecisionStatus.ILLEGAL, "ウエポン自身を装備先にはできません")
    battle = next((z for z in game_state.zones if z.zone_id == battle_zone_id), None)
    if battle is None:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンを特定できません")
    cards = {c.instance_id: c for z in game_state.zones for c in z.cards}
    weapon, host = cards.get(weapon_instance_id), cards.get(host_instance_id)
    if weapon is None or host is None:
        return stop(DecisionStatus.ILLEGAL, "ウエポンまたは装備先カードがゲーム状態に存在しません")
    battle_ids = {c.instance_id for c in battle.cards}
    if weapon_instance_id not in battle_ids or host_instance_id not in battle_ids:
        return stop(DecisionStatus.ILLEGAL, "ウエポンと装備先はバトルゾーンに必要です")
    definitions = {}
    for d in card_catalog.definitions:
        if d.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[d.card_definition_id] = d
    wd, hd = definitions.get(weapon.card_definition_id), definitions.get(host.card_definition_id)
    if wd is None or hd is None:
        return stop(DecisionStatus.UNKNOWN, "公式カード定義がカタログにありません")
    if wd.validate() or hd.validate():
        return stop(DecisionStatus.UNKNOWN, "カード定義の検証に失敗しました")
    if len(wd.faces) != 1 or len(hd.faces) != 1:
        return stop(DecisionStatus.UNKNOWN, "複数面カードの有効面を特定できません")
    if not WEAPON_TYPES.intersection(wd.faces[0].card_types):
        return stop(DecisionStatus.ILLEGAL, "公式カード定義上、ドラグハート・ウエポンではありません")
    if "クリーチャー" not in hd.faces[0].card_types:
        return stop(DecisionStatus.ILLEGAL, "305.2: ウエポンの装備先はクリーチャーでなければなりません")
    if any(a.weapon_instance_id == weapon_instance_id for a in game_state.weapon_attachments):
        return stop(DecisionStatus.ILLEGAL, "このウエポンは既に装備先を持っています")
    updated = replace(game_state, weapon_attachments=game_state.weapon_attachments + (WeaponAttachment(weapon_instance_id, host_instance_id),), revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "装備後のゲーム状態が不整合です")
    return WeaponActionResult(RuleDecision(DecisionStatus.LEGAL, "確認済みの出場許可とカード特性に基づき装備関係を記録しました。位相は装備先と独立して保持されます", SOURCE), updated)
