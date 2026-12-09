"""Keep the last published pre-match odds for games that have started."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

GROUPS = ('matches', 'schedule')


def fixture_key(match):
    event = (match.get('rezultati') or {}).get('event')
    return match['league'], event or match['id']


def retain_started(current, previous, cutoff):
    start, end = current['start'], current['end']
    latest = {fixture_key(match):match for group in GROUPS for match in current.get(group, [])}
    retained = {}
    for snapshot in previous:
        if (snapshot['start'], snapshot['end']) != (start, end):
            continue
        for group in GROUPS:
            for match in snapshot.get(group, []):
                kickoff = match['start']
                if not start <= kickoff < end or kickoff > cutoff:
                    continue
                key = fixture_key(match)
                # A changed kickoff means the match may still be upcoming.
                if key in latest and latest[key]['start'] != kickoff:
                    continue
                backup = (match.get('backup') or {}).get('prices')
                double_chance = (match.get('double_chance') or {}).get('prices')
                if any(match.get('prices') or []) or any(backup or []) or any(double_chance or []):
                    retained.setdefault(key, (group, match))

    for group in GROUPS:
        fixtures = [match for match in current.get(group, []) if fixture_key(match) not in retained]
        fixtures.extend(match for source, match in retained.values() if source == group)
        current[group] = sorted(fixtures, key=lambda match:(match['start'], match['league'], match['id']))
    return len(retained)


def main():
    destination, previous, prepared = map(Path, sys.argv[1:])
    snapshot = json.loads(destination.read_text(encoding='utf-8'))
    sources = [json.loads(previous.read_text(encoding='utf-8'))] if previous.is_file() else []
    if prepared.is_file():
        sources.extend(json.loads(prepared.read_text(encoding='utf-8')))
    cutoff = int(datetime.now(timezone.utc).timestamp()*1000)
    retained = retain_started(snapshot, sources, cutoff)
    destination.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Retained odds on {retained} started fixtures')


if __name__ == '__main__':
    main()
