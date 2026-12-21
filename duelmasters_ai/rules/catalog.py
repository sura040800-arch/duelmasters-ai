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
    RuleReference("102", "プレイヤー", Coverage.NOT_IMPLEMENTED,
                  "ターン・プレイヤー、非ターン・プレイヤー等のプレイヤー規則の全体実装は未完了。"),
    RuleReference("106", "文明", Coverage.NOT_IMPLEMENTED,
                  "文明の定義、複数文明、文明参照・変更に関する規則の全体実装は未完了。"),
    RuleReference("108-118", "数・カード・能力・タイミング・コスト・シールド・ドロー・バトル・封印・超次元・超GR", Coverage.NOT_IMPLEMENTED,
                  "各基本規則の詳細な状態変化・計算・タイミング・例外処理の全体実装は未完了。"),
    RuleReference("109.2a-109.2c", "複数カード構成とエレメント", Coverage.NOT_IMPLEMENTED,
                  "効果がカードを選ぶ場合の単一カード選択、構成カードの離脱、複数カードで構成されたエレメントへの能力適用、オーラ/魔導具とクロスギア/ウエポンの構成上の違いは未実装。"),
    RuleReference("200-203", "カード総則・コスト・カード名・種族", Coverage.NOT_IMPLEMENTED,
                  "カード情報の参照・特性定義・変更と例外裁定の全体実装は未完了。"),
    RuleReference("205-208", "テキストボックス・パワー・マナシンボル・その他情報群", Coverage.NOT_IMPLEMENTED,
                  "カード特性の参照・計算・特性変更と例外裁定の全体実装は未完了。"),
    RuleReference("700-703", "その他のルール・キーワード処理・ターン起因処理・状況起因処理", Coverage.NOT_IMPLEMENTED,
                  "キーワード処理、ターン起因処理、状況起因処理の全体実装は未完了。703.3の再チェックオーケストレーターと、700.3の破壊・離脱禁止効果を個別確認したうえでの単一カードのパワー0以下クリーチャーの同時破壊（703.4c）は部分実装。バトル敗者の破壊処理にも700.3の保護確認を追加。全条件の自動検出、破壊置換、複数カード構成、他の703.4項目は未実装。"),
    RuleReference("800", "特別なカードの総則", Coverage.NOT_IMPLEMENTED,
                  "特別なカードに共通する特性・構成・状態変化の総則は未実装。"),
    RuleReference("204", "カードタイプ", Coverage.NOT_IMPLEMENTED,
                  "カードタイプ・複合タイプ・特殊タイプの参照規則を網羅的に実装する作業は未完了。"),
    RuleReference("204.2", "カードタイプの一覧", Coverage.NOT_IMPLEMENTED,
                  "Ver.1.55に列挙された18種のカードタイプを特性として識別し、タイプ参照効果へ反映する処理は未実装。"),
    RuleReference("204.3", "特殊タイプ", Coverage.NOT_IMPLEMENTED,
                  "進化、サイキック、サイキック・スーパー、エグザイル、ドラグハート、禁断、D2、NEO、GR、スター進化等をカードタイプと区別して扱う処理は未実装。"),
    RuleReference("300.1", "カードタイプ総則", Coverage.NOT_IMPLEMENTED,
                  "カードタイプの一覧とタイプ別規則への接続は未実装。"),
    RuleReference("301", "クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "召喚・バトルゾーンへの配置・攻撃・ブロック・パワー・能力・状態起因処理の完全な実装は未完了。"),
    RuleReference("302", "呪文", Coverage.NOT_IMPLEMENTED,
                  "唱える宣言、コスト支払い、解決、解決後の移動、S・トリガー等の完全な実装は未完了。"),
    RuleReference("303", "クロスギア", Coverage.NOT_IMPLEMENTED,
                  "クロスギアのジェネレート、ターン/ステップと実コスト支払いの統合、能力適用は未実装。単一面の公式カード定義と事前検証済み支払い/効果許可を条件とするクロス/付け替え、関係データ、クロス先離脱時の残留・関係解除は実装。"),
    RuleReference("304", "城", Coverage.NOT_IMPLEMENTED,
                  "城の要塞化タイミング/コスト支払いの統合とS・トリガー解決自体は未実装。シールドへの関係記録、事前確認済みコストでの要塞化、シールド離脱後に全ての城を墓地へ置く専用処理は実装。"),
    RuleReference("305", "ウエポン", Coverage.NOT_IMPLEMENTED,
                  "ドラグハート・ウエポンの装備関係と位相独立性の記録、および事前確認済みの装備指示による装備は実装。ドラグハート出場処理、龍解/龍回避、置換効果と装備先離脱の完全統合は未実装。装備先離脱後の関係解除、および置換効果がない単独ウエポンを703.4mで墓地に置き807.4bで持ち主の超次元ゾーンへ戻す専用処理は実装。誘発効果の解決は外部処理。"),
    RuleReference("306", "フォートレス", Coverage.NOT_IMPLEMENTED,
                  "事前確認済みのドラグハート出場指示によるフォートレス面の配置と、306.3の横向き正位置の記録は実装。ドラグハート出場手順、龍解/龍回避、置換効果、面変更と移動処理の統合は未実装。"),
    RuleReference("307", "鼓動", Coverage.NOT_IMPLEMENTED,
                  "禁断の鼓動等の配置、封印・禁断解放・裏返しの状態遷移は未実装。"),
    RuleReference("308", "フィールド", Coverage.NOT_IMPLEMENTED,
                  "D2/最終禁断等を含む配置、複数存在時の扱い、面変化と移動処理は未実装。"),
    RuleReference("309", "コア", Coverage.NOT_IMPLEMENTED,
                  "コアの配置・付随カードとの関係・移動処理は未実装。"),
    RuleReference("311", "儀・星雲", Coverage.NOT_IMPLEMENTED,
                  "儀/星雲の配置、条件達成、零龍卍誕等の複数パーツ状態遷移は未実装。"),
    RuleReference("312", "Artifact", Coverage.NOT_IMPLEMENTED,
                  "Artifact固有のカードタイプ・配置・実行・移動処理は未実装。"),
    RuleReference("313", "土地", Coverage.NOT_IMPLEMENTED,
                  "土地のカードタイプ・プレイ・配置・効果処理は未実装。"),
    RuleReference("314", "ルール・プラス", Coverage.NOT_IMPLEMENTED,
                  "ルール・プラスのゲーム開始時適用・継続ルール変更の処理は未実装。"),
    RuleReference("315", "タマシード", Coverage.NOT_IMPLEMENTED,
                  "タマシードの使用・配置・クリーチャー化等の状態変化と裁定は未実装。"),
    RuleReference("316", "エレメント", Coverage.NOT_IMPLEMENTED,
                  "エレメントとしての特性参照、カードタイプをまたぐ効果適用と相互作用は未実装。"),
    RuleReference("317", "デュエリスト", Coverage.NOT_IMPLEMENTED,
                  "デュエリストのカードタイプ、ゲームへの導入・配置・固有処理は未実装。"),
    RuleReference("310.1-310.8b", "オーラ", Coverage.NOT_IMPLEMENTED,
                  "GRへの装着/GR召喚、装着前に対象が離れた場合、複数枚の重ね順、パワーと能力の付与、進化後の残留、構成カードとしての同時ゾーン移動、2026年4月の公式FAQ変更を含む実処理は未実装。"),
    RuleReference("300-317", "基本カードタイプ・特殊カードタイプ", Coverage.NOT_IMPLEMENTED,
                  "クリーチャー、呪文、クロスギア、城、セル、ウエポン、フォートレス、鼓動、フィールド、コア、オーラ、儀/星雲、Artifact、土地、ルール・プラス、タマシード、デュエリストの個別処理・相互作用は未実装。"),
    RuleReference("400-410", "ゾーンと保留状態", Coverage.NOT_IMPLEMENTED,
                  "山札、手札、バトルゾーン、墓地、マナ、シールド、超次元、超GR、保留状態、深淵ゾーンの移動・公開情報・置換/状況起因処理の全体実装は未完了。"),
    RuleReference("500-512", "ターンの構造", Coverage.NOT_IMPLEMENTED,
                  "各ステップの進行とステップ間の遷移は未実装。"),
    RuleReference("600-609", "カードの実行・能力・効果", Coverage.NOT_IMPLEMENTED,
                  "カード実行、誘発・常在能力、効果、置換効果の処理は未実装。"),
    RuleReference("801", "進化クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "進化元の指定、重ね方、進化処理、構成カードのゾーン移動と例外裁定は未実装。"),
    RuleReference("802", "NEOクリーチャー", Coverage.NOT_IMPLEMENTED,
                  "NEO進化を含む出し方・進化条件・状態管理は未実装。"),
    RuleReference("803", "G-NEOクリーチャー", Coverage.NOT_IMPLEMENTED,
                  "G-NEOの進化・リンク関連処理と個別裁定は未実装。"),
    RuleReference("804", "ゴッド", Coverage.NOT_IMPLEMENTED,
                  "G・リンク、位置関係、リンク成立条件の継続確認、解除、複数リンク分離、効果引き継ぎ、例外裁定は未実装。"),
    RuleReference("805-806", "サイキック・クリーチャー／サイキック・スーパー・クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "両面・覚醒・リンク/合体を含む超次元カードの状態遷移は未実装。"),
    RuleReference("807-808", "ドラグハート／ドラグハート・スーパー・クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "龍解の明示的な面変化と位相維持、龍回避の置換アクション（事前確認済みの離脱イベント/能力条件/置換選択、低コスト面への変更、付属ウエポンの関係解除）は部分実装。ドラグハート出場、置換効果選択の自動化、付属ウエポンの状況起因処理スケジューリング、カード固有能力の自動解釈と全体統合は未実装。"),
    RuleReference("809", "禁断の鼓動", Coverage.NOT_IMPLEMENTED,
                  "封印、禁断解放、禁断クリーチャーへの状態遷移は未実装。"),
    RuleReference("810", "ツインパクト", Coverage.NOT_IMPLEMENTED,
                  "上下のカード面の選択、特性参照、実行後のゾーン移動と裁定は未実装。"),
    RuleReference("811", "GRクリーチャー", Coverage.NOT_IMPLEMENTED,
                  "超GRゾーン、GR召喚、超GRの処理とカード固有例外は未実装。"),
    RuleReference("812", "零龍の儀・零龍星雲", Coverage.NOT_IMPLEMENTED,
                  "儀の達成、零龍卍誕、複数パーツの状態管理は未実装。"),
    RuleReference("813", "スター進化クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "離れる時の置換効果、進化元の残留、他の置換効果との優先関係は未実装。"),
    RuleReference("814", "キング・セル（Volzeos-Balamord／新世界秩序）", Coverage.NOT_IMPLEMENTED,
                  "キング・セルは単独実行不可。3種セルからキング・クリーチャーを召喚する処理に加え、《新世界王の創造》《新世界王の破壊》の2種を条件に《新世界秩序》を唱えるカード固有処理も要確認。保留状態・マナ支払い・文明・合体タイミング・セル離脱と置換効果は未実装。"),
    RuleReference("815", "S-MAX進化クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "S-MAX進化の実行条件、重ね方、離脱・手札戻し等の裁定は未実装。"),
    RuleReference("816", "ハイパーモード", Coverage.NOT_IMPLEMENTED,
                  "ハイパーモードの状態・条件・能力適用は未実装。"),
    RuleReference("817", "ドリームレア", Coverage.NOT_IMPLEMENTED,
                  "ドリームレアに関するカード固有ルール・制限の実装確認は未完了。"),
    RuleReference("818", "超魂X", Coverage.NOT_IMPLEMENTED,
                  "超魂Xの装着・構成・ゾーン移動と個別裁定は未実装。"),
    RuleReference("819", "WDフィールド", Coverage.NOT_IMPLEMENTED,
                  "WDフィールドの配置・状態・特性参照の実装確認は未完了。"),
    RuleReference("820-821", "デュエルメイト／デュエルメイト・スーパー・クリーチャー", Coverage.NOT_IMPLEMENTED,
                  "デュエルメイトの構成・変化・ゾーン移動の処理は未実装。"),
    RuleReference("822", "G城", Coverage.NOT_IMPLEMENTED,
                  "G城の配置・構成・関連する状態処理は未実装。"),
    RuleReference("823.1-823.2a", "ディメンジョン・カード", Coverage.NOT_IMPLEMENTED,
                  "Ver.1.55 823.1-823.2a・109.2a-109.2cと公式Q&A 49932・49933、公式カード記載を確認。ゾーン上のカードタイプ・文明の両面投影、呪文面のみ・合体面のみの特性投影、カード名参照、セル単独実行禁止、4種カードの墓地合体事前検証、召喚完了後の4物理カード構成登録、コントローラー記録、109.2aの単体カード選択範囲・109.2cの構成カード効果範囲補助、カード記載の離脱／敗北置換能力の選択事前検証を部分実装。マナ支払いから合体召喚の一連処理、カード移動・シャッフル・山札下送り、召喚時誘発、置換適用、109.2bの構成一部離脱処理、未確認ID正規化は未実装。CoverageはNOT_IMPLEMENTEDを維持し、未対応の関連行動はUNKNOWNで停止する。"),
)


def validate_rule_catalog(
    references: tuple[RuleReference, ...] = CORE_RULE_REFERENCES,
) -> tuple[str, ...]:
    """Validate catalog metadata without inferring any rule behavior.

    Invalid containers, entries, fields, coverage values, and duplicate
    section keys are reported as structural errors. This does not establish
    that a referenced rule was interpreted correctly or implemented.
    """
    if not isinstance(references, tuple):
        return ("rule references は tuple である必要があります",)

    errors: list[str] = []
    seen_sections: set[str] = set()
    for index, reference in enumerate(references):
        if not isinstance(reference, RuleReference):
            errors.append(f"rule reference[{index}] が不正です")
            continue
        if not isinstance(reference.section, str) or not reference.section.strip():
            errors.append(f"rule reference[{index}] の section が不正です")
        elif reference.section in seen_sections:
            errors.append(f"rule reference[{index}] の section が重複しています")
        else:
            seen_sections.add(reference.section)
        if not isinstance(reference.topic, str) or not reference.topic.strip():
            errors.append(f"rule reference[{index}] の topic が不正です")
        if not isinstance(reference.coverage, Coverage):
            errors.append(f"rule reference[{index}] の coverage が不正です")
        if not isinstance(reference.note, str):
            errors.append(f"rule reference[{index}] の note が不正です")
    return tuple(errors)


def get_rule_reference(section: str) -> RuleReference | None:
    """Find an exact section reference; malformed input and absence return None."""
    if not isinstance(section, str) or not section.strip():
        return None
    return next((item for item in CORE_RULE_REFERENCES if item.section == section), None)
