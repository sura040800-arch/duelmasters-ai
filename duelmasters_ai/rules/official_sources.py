"""Official Duel Masters rules and ruling source registry.

URLs are authoritative entry points, not a locally mirrored or fully indexed
rulings database. Individual Q&A answers must be retrieved and verified before
being used to decide a game action.
"""

# Confirmed against the official index on 2026-12-21.
OFFICIAL_RULES_VERSION = "1.55"
OFFICIAL_RULES_UPDATED = "2026-12-18"
OFFICIAL_RULES_INDEX_URL = "https://dm.takaratomy.co.jp/rule/rulechange/"
OFFICIAL_RULES_PDF_URL = "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf"
OFFICIAL_RULINGS_INDEX_URL = "https://dm.takaratomy.co.jp/rule/rulechange/change/"
OFFICIAL_QA_INDEX_URL = "https://dm.takaratomy.co.jp/rule/qa/"


class RulingEvidenceStatus:
    NOT_RETRIEVED = "not_retrieved"
    RETRIEVED_NEEDS_REVIEW = "retrieved_needs_review"
    VERIFIED = "verified"


def ruling_may_decide(status: str) -> bool:
    """Only individually reviewed official answers may decide a ruling."""
    return status == RulingEvidenceStatus.VERIFIED
