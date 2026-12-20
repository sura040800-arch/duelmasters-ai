"""Traceable index of official rules reviewed for implementation planning.

This catalog records references and coverage status; it is not itself an
implementation of the rules. Do not infer legality from catalog presence.
"""

from dataclasses import dataclass
from enum import Enum


OFFICIAL_RULES_VERSION = "1.55"
OFFICIAL_RULES_UPDATED = "2026-12-18"
OFFICIAL_RULES_URL = "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf"


class Coverage(str, Enum):
    REFERENCE_RECORDED = "reference_recorded"
    IMPLEMENTED_AND_TESTED = "implemented_and_tested"
    NOT_IMPLEMENTED = "not_implemented"


@dataclass(frozen=True)
class RuleReference:
    section: str
    topic: str
    coverage: Coverage
    note: str


CORE_RULE_REFERENCES: tuple[RuleReference, ...] = (
    RuleReference("100.1-100.5", "ゲームに必要なもの", Coverage.REFERENCE_RECORDED,
                  "対戦人数、デッキ・追加ゾーン、開始時のカードに関する規定。"),
    RuleReference("101.1", "カードの効果とルールの優先", Coverage.REFERENCE_RECORDED,
                  "カードの文章がルールと直接矛盾する場合の優先関係。"),
    RuleReference("101.2", "できない効果の優先", Coverage.REFERENCE_RECORDED,
                  "「できる」と「できない」が同時に存在する場合の優先関係。"),
    RuleReference("101.3", "可能な指示の実行", Coverage.REFERENCE_RECORDED,
                  "実行不能な部分があっても可能な部分を行う原則。"),
    RuleReference("101.4-101.4g", "効果処理の優先と待機", Coverage.REFERENCE_RECORDED,
                  "S・トリガー等、ターン・プレイヤー、待機中効果の処理順。"),
    RuleReference("101.5-101.5b", "置換効果", Coverage.REFERENCE_RECORDED,
                  "同一イベントへの置換回数と複数置換効果の優先。"),
    RuleReference("103.1-103.5", "ゲームの始め方", Coverage.REFERENCE_RECORDED,
                  "デッキ確認、シールド・手札準備、先攻決定、初回ドロー。"),
    RuleReference("104.1-104.2c", "勝利条件", Coverage.REFERENCE_RECORDED,
                  "即時終了、ダイレクトアタック、山札、効果による勝敗。"),
    RuleReference("105.1-105.6", "位相", Coverage.REFERENCE_RECORDED,
                  "タップ・アンタップと位相変更の制限。"),
    RuleReference("107.1-107.2", "マナ", Coverage.REFERENCE_RECORDED,
                  "マナの用途、発生源と文明。"),
    RuleReference("500-512", "ターンの構造", Coverage.NOT_IMPLEMENTED,
                  "各ステップの進行とステップ間の遷移は未実装。"),
    RuleReference("600-609", "カードの実行・能力・効果", Coverage.NOT_IMPLEMENTED,
                  "カード実行、誘発・常在能力、効果、置換効果の処理は未実装。"),
    RuleReference("823.1-823.2a", "ディメンジョン・カード", Coverage.NOT_IMPLEMENTED,
                  "Ver.1.55の新設規定。呪文面とセル面の特性分離、指定ゾーンのセル合体、合体後特性の適用は仕様確認済みだが、複数物理カードの実行処理は未実装。関連行動はUNKNOWNとして扱う。"),
)


def get_rule_reference(section: str) -> RuleReference | None:
    """Find an exact section reference; absence never implies a rule is irrelevant."""
    return next((item for item in CORE_RULE_REFERENCES if item.section == section), None)
