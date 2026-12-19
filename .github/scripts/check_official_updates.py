#!/usr/bin/env python3
"""Detect changes on official Duel Masters rules and ruling index pages.

This watcher only detects source-page changes. It never imports a ruling,
changes the active rules version, or marks an interaction verified.
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / 'data' / 'official_sources' / 'watch_state.json'
REPORT = ROOT / 'official-update-report.md'
SOURCES = {
    'comprehensive_rules': 'https://dm.takaratomy.co.jp/rule/rulechange/',
    'latest_rulings': 'https://dm.takaratomy.co.jp/rule/rulechange/change/',
    'card_qa_index': 'https://dm.takaratomy.co.jp/rule/qa/',
}

def fetch(url):
    request = Request(url, headers={'User-Agent': 'DuelMastersAI-OfficialRuleWatcher/1.0'})
    with urlopen(request, timeout=30) as response:
        body = response.read()
        return hashlib.sha256(body).hexdigest(), response.geturl(), response.status

def main():
    current = {}
    errors = []
    for key, url in SOURCES.items():
        try:
            digest, final_url, status = fetch(url)
            current[key] = {'url': final_url, 'sha256': digest, 'http_status': status}
        except Exception as exc:
            errors.append(f'{key}: {type(exc).__name__}: {exc}')

    previous = json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else None
    first_run = previous is None
    changed = []
    if previous is not None:
        for key, item in current.items():
            old = previous.get('sources', {}).get(key, {}).get('sha256')
            if old is not None and old != item['sha256']:
                changed.append(key)
            elif old is None:
                changed.append(key)

    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'sources': current,
        'fetch_errors': errors,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    lines = ['# Official rules/rulings source change report', '',
             f"Checked: {datetime.now(timezone.utc).isoformat()}", '',
             '## Source pages']
    for key, item in current.items():
        lines.append(f"- {key}: HTTP {item['http_status']} — {item['url']}")
    if errors:
        lines += ['', '## Fetch errors'] + [f'- {error}' for error in errors]
    if first_run:
        lines += ['', 'Initial baseline captured. No change alert is raised on this first run.']
    elif changed:
        lines += ['', '## Changed pages'] + [f'- {key}' for key in changed]
        lines += ['', 'Manual review required: compare the official source, identify the exact rule/Q&A changes, update tests, and review before changing engine behavior.']
    elif not errors:
        lines += ['', 'No source-page changes detected.']
    else:
        lines += ['', 'One or more sources could not be fetched. Treat the current ruleset as requiring manual freshness review.']
    REPORT.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    output = os.environ.get('GITHUB_OUTPUT')
    if output:
        with open(output, 'a', encoding='utf-8') as handle:
            handle.write(f"changed={'true' if changed or errors else 'false'}\n")
            handle.write(f"first_run={'true' if first_run else 'false'}\n")
    print('\n'.join(lines))

if __name__ == '__main__':
    main()