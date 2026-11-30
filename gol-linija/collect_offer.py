"""Create a Gol Linija offer from public FairXG football pages."""
import argparse
from datetime import datetime, time, timedelta, timezone
from html import unescape
import json
from pathlib import Path
import re
import time as clock
import unicodedata
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ZONE = ZoneInfo('Europe/Sarajevo')
SOURCE = 'https://fairxg.com'
LEAGUES = ('E0', 'SP1', 'D1', 'I1', 'F1', 'N1', 'B1', 'SC0', 'POL', 'CL', 'EL', 'ECL')
ESPN = ('eng.1', 'esp.1', 'ger.1', 'ita.1', 'fra.1', 'ned.1', 'bel.1', 'sco.1', None,
        'uefa.champions', 'uefa.europa', 'uefa.europa.conf')
ALIASES = {'roma':'as roma', 'standard':'standard liege', 'celta':'celta vigo',
           'st gilloise':'union st gilloise', 'gent':'kaa gent',
           'dortmund':'borussia dortmund', 'leverkusen':'bayer leverkusen',
           'nijmegen':'nec nijmegen', 'twente':'fc twente', 'sociedad':'real sociedad',
           'monaco':'as monaco', 'milan':'ac milan', 'espanol':'espanyol',
           'hull':'hull city', 'nott m forest':'nottingham forest',
           'newcastle':'newcastle united', 'man united':'manchester united',
           'ath madrid':'atletico madrid', 'tottenham':'tottenham hotspur'}


def offer_window(now, next_window=False):
    boundaries = [datetime.combine(now.date() + timedelta(days=day), time(9), ZONE)
                  for day in range(-7, 8)
                  if (now.date() + timedelta(days=day)).weekday() in (1, 4)]
    index = next(i for i, boundary in enumerate(boundaries) if boundary > now)
    return tuple(boundaries[index:index + 2] if next_window else boundaries[index-1:index+1])


def fetch(url):
    request = Request(url, headers={'User-Agent':'GolLinija/1.0 (football offer snapshots)'})
    with urlopen(request, timeout=25) as response:
        return response.read().decode()


def milliseconds(when):
    return int(when.timestamp() * 1000)


def list_matches(html, start, end):
    if 'data-kickoff=' not in html or 'data-comp=' not in html:
        raise ValueError('FairXG did not return a recognizable fixture list')
    for row in re.findall(r'<a class="mrow\s[^>]*>.*?</a>', html, re.S):
        league = re.search(r'data-comp="([^"]+)', row)
        kickoff = re.search(r'data-kickoff="([^"]+)', row)
        if not kickoff or not league or league[1] not in LEAGUES:
            continue
        when = datetime.fromisoformat(kickoff[1])
        if not start <= when < end:
            continue
        path = re.search(r'href="(/sport/football/match/[a-z0-9-]+)"', row)
        teams = [unescape(name.strip()) for name in re.findall(r'<span class="name[^"]*">([^<]+)</span>', row)]
        prices = [float(value) for value in re.findall(r'class="cell-o">([0-9.]+)</span>', row)[:3]]
        pct = [int(value) for value in re.findall(r'class="cell-v">(\d+)%</span>', row)[:3]]
        if not path or len(teams) != 2 or len(prices) != 3 or len(pct) != 3:
            raise ValueError(f'Incomplete fixture in {league[1]} at {when}')
        yield dict(id=f'fairxg:{kickoff[1]}:{path[1]}', league=LEAGUES.index(league[1]),
                   home=teams[0], away=teams[1], start=milliseconds(when),
                   prices=prices, probabilities=pct, source=SOURCE + path[1])


def add_markets(match, html):
    kickoff = re.search(r'class="mh-when" data-kickoff-long="([^"]+)', html)
    if not kickoff or milliseconds(datetime.fromisoformat(kickoff[1])) != match['start']:
        raise ValueError(f"Fixture detail timestamp differs from listing: {match['source']}")
    for label in ('Both score: yes', 'Over 2.5', 'Over 1.5'):
        pattern = r'<div class="mkt"><span>' + re.escape(label) + r'</span><b>(\d+)%</b><small>([0-9.]+)</small></div>'
        found = re.search(pattern, html)
        if not found:
            raise ValueError(f"Missing {label} at {match['source']}")
        match['probabilities'].append(int(found[1]))
        match['prices'].append(float(found[2]))
    if not all(0 <= p <= 100 for p in match['probabilities']) or not all(p >= 1 for p in match['prices']):
        raise ValueError(f"Invalid probabilities or odds: {match['source']}")


def normalize(name):
    name = unicodedata.normalize('NFKD', name.lower())
    name = ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in name if not unicodedata.combining(c))))
    return ALIASES.get(name, name)


def link_scores(fixtures):
    feeds = {}
    for match in fixtures:
        league = ESPN[match['league']]
        if not league:
            continue
        date = datetime.fromtimestamp(match['start']/1000, timezone.utc).strftime('%Y%m%d')
        key = league, date
        if key not in feeds:
            try:
                feeds[key] = json.loads(fetch(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/scoreboard?dates={date}'))['events']
            except (OSError, ValueError, KeyError) as error:
                print(f'ESPN {league} {date}: {error}')
                feeds[key] = []
        linked = []
        for event in feeds[key]:
            if milliseconds(datetime.fromisoformat(event['date'])) != match['start']:
                continue
            teams = {team['homeAway']:{normalize(team['team'].get(field) or '') for field in
                     ('displayName','shortDisplayName','name','location')}
                     for team in event['competitions'][0]['competitors']}
            if all(normalize(match[side]) in teams.get(side, set()) for side in ('home','away')):
                linked.append(str(event['id']))
        if len(linked) == 1:
            match['scoreboard'] = dict(league=league, date=date, event=linked[0])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--next-window', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    now = datetime.now(ZONE)
    start, end = offer_window(now, args.next_window)
    fixtures = list(list_matches(fetch(SOURCE+'/sport/football'), start, end))
    if len({match['id'] for match in fixtures}) != len(fixtures):
        raise ValueError('Duplicate fixtures in FairXG listing')
    for match in fixtures:
        add_markets(match, fetch(match['source']))
        clock.sleep(0.5)
    link_scores(fixtures)
    fixtures.sort(key=lambda fixture:(fixture['start'],fixture['league'],fixture['id']))
    snapshot = dict(start=milliseconds(start), end=milliseconds(end), matches=fixtures,
                    source='FairXG', generated_at=datetime.now(timezone.utc).isoformat())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temp = args.output.with_suffix('.tmp')
    temp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temp.replace(args.output)
    print(f'{start.isoformat()} → {end.isoformat()}: {len(fixtures)} matches; {sum("scoreboard" in m for m in fixtures)} with ESPN mapping')


if __name__ == '__main__':
    main()
