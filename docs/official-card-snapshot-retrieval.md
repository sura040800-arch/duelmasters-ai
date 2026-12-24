# Official card page snapshot retrieval

`duelmasters_ai.rules.official_card_snapshot` retrieves one exact Takara Tomy card-detail URL (`https://dm.takaratomy.co.jp/card/detail/?id=<card_id>`) and records the raw HTML bytes, retrieval timestamp, final URL, content type, and SHA-256 digest.

The adapter rejects malformed card IDs, redirects away from the exact requested URL, non-HTML responses, empty responses, and responses larger than 2 MiB. The digest detects accidental changes to the captured bytes.

## Important boundary

A snapshot and its digest are an auditable retrieval record, not a digital signature. A caller able to construct arbitrary Python objects can fabricate a snapshot, and a digest does not prove that a human reviewed the card text or applicable Q&A. This module does not classify abilities, authorize execution, or make Dimension Cell characteristics available to game logic.

Next required work: parse the retrieved official page structure, bind every parsed face and the combined face to the same exact physical print ID, compare all printed fields losslessly, and separately record applicable official rule/Q&A review. Until then, the existing UNKNOWN behavior remains required.
