"""Collect the Gol Linija betting offer and the schedule for the new leagues."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from html import unescape
import json
from pathlib import Path
import re
import time as clock
import unicodedata
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import sportbet

ZONE = ZoneInfo('Europe/Sarajevo')
SOURCE = 'https://fairxg.com'
LEAGUES = ('E0', 'SP1', 'D1', 'I1', 'F1', 'N1', 'B1', 'SC0', 'POL', 'CL', 'EL', 'ECL', 'T1',
           'SWE', 'NOR', 'D2', 'E1', 'SRB', 'AUT', 'SWZ', 'P1')
SCHEDULE_COMPETITIONS = ('CL', 'EL', 'ECL', 'T1', 'SWE', 'NOR', 'D2', 'E1', 'SRB', 'AUT', 'SWZ', 'P1')
SCHEDULE_LEAGUES = tuple(LEAGUES.index(code) for code in SCHEDULE_COMPETITIONS)
BET365_HUB = 'https://www.bet365.com/hub/en-gb/football/football-competitions/'
BET365_PAGES = {'CL':'champions-league', 'EL':'europa-league', 'ECL':'conference-league-betting'}
ESPN = ('eng.1', 'esp.1', 'ger.1', 'ita.1', 'fra.1', 'ned.1', 'bel.1', 'sco.1', None,
        'uefa.champions', 'uefa.europa', 'uefa.europa.conf', 'tur.1',
        'swe.1', 'nor.1', 'ger.2', 'eng.2', None, 'aut.1', 'sui.1', 'por.1')
ALIASES = {'roma':'as roma', 'standard':'standard liege', 'celta':'celta vigo',
           'st gilloise':'union st gilloise', 'gent':'kaa gent',
           'dortmund':'borussia dortmund', 'leverkusen':'bayer leverkusen',
           'nijmegen':'nec nijmegen', 'twente':'fc twente', 'sociedad':'real sociedad',
           'monaco':'as monaco', 'milan':'ac milan', 'espanol':'espanyol',
           'hull':'hull city', 'nott m forest':'nottingham forest',
           'newcastle':'newcastle united', 'man united':'manchester united',
           'ath madrid':'atletico madrid', 'tottenham':'tottenham hotspur',
           'vallecano':'rayo vallecano', 'ath bilbao':'athletic club',
           'sp braga':'braga', 'sp lisbon':'sporting', 'academico viseu':'academico de viseu',
           'fc porto':'porto'}


RESULTS_LEAGUES = ('engleska/premier-league','spanjolska/laliga','njemacka/bundesliga',
                   'italija/serie-a','francuska/ligue-1','nizozemska/eredivisie',
                   'belgija/jupiler-pro-league','skotska/premiership','poljska/ekstraklasa',
                   'europa/liga-prvaka','europa/europska-liga','europa/konferencijska-liga',
                   'turska/super-lig', 'svedska/allsvenskan', 'norveska/eliteserien',
                   'njemacka/2-bundesliga', 'engleska/championship', 'srbija/mozzart-bet-super-liga',
                   'austrija/bundesliga', 'svicarska/super-league', 'portugal/liga-portugal')
RESULTS_ALIASES = {'korona kielce':'korona','bayern munich':'bayern','ath madrid':'atletico madrid',
                   'man united':'manchester utd','manchester united':'manchester utd',
                   'nott m forest':'nottingham forest','ath bilbao':'athletic bilbao',
                   'st gilloise':'royale union sg','standard':'st liege','espanol':'espanyol',
                   'sociedad':'real sociedad','man city':'manchester city','dundee':'dundee fc',
                   'dundee united':'dundee utd','celta':'celta vigo','leverkusen':'bayer leverkusen',
                   'dortmund':'borussia dortmund','nijmegen':'nec nijmegen','twente':'fc twente',
                   'as roma':'roma','paris sg':'psg','santander':'r santander',
                   'la coruna':'dep a coruna','fc koln':'1 fc koln','m gladbach':'b monchengladbach',
                   'hamburg':'hsv','vallecano':'rayo vallecano','ein frankfurt':'eintracht frankfurt',
                   'psv eindhoven':'psv','for sittard':'fortuna sittard','go ahead eagles':'g a eagles',
                   'schalke 04':'schalke','milan':'ac milan',
                   'sheffield utd':'sheffield united', 'sheff utd':'sheffield united',
                   'wba':'west brom', 'derby county':'derby', 'lincoln city':'lincoln',
                   'wolverhampton':'wolves', 'hamarkameratene':'hamkam', 'kongsvinger il':'kongsvinger',
                   'austria wien':'austria vienna', 'grazer ak':'grazer', 'scr altach':'altach',
                   'sp braga':'braga', 'sp lisbon':'sporting', 'estoril praia':'estoril',
                   'estrela amadora':'estrela', 'nacional madeira':'nacional'}
BET365_NAMES = {
    'sabah':'sabah fc', 'viking fk':'viking', 'slavia prague':'slavia prag',
    'man utd':'manchester utd', 'aek athens':'aek', 'real betis':'betis',
    'shakhtar donetsk':'shakhtar', 'fc porto':'porto', 'inter milan':'inter',
    'vfb stuttgart':'stuttgart', 'lask linz':'lask', 'az':'az alkmaar',
    'sk sturm graz':'sturm graz', 'dinamo zagreb':'dinamo', 'tsg hoffenheim':'hoffenheim',
    'nk celje':'celje', 'olympiacos':'olympiakos', 'jagiellonia bialystok':'jagiellonia',
    'omonia nicosia':'omonia', 'hapoel beer sheva':'h beer sheva', 'nec':'nec nijmegen',
    'union saint gilloise':'royale union sg', 'fc salzburg':'salzburg',
    'sparta prague':'sparta prag', 'lech poznan':'lech', 'ferencvarosi tc':'ferencvaros',
    'levski sofia':'levski', 'cs u craiova':'univ craiova', 'sc freiburg':'freiburg',
    'inter club d escaldes':'inter escaldes',
    'lincoln red imps fc':'lincoln', 'sk brann':'brann', 'fk jablonec':'jablonec',
    'fc iberia 1999':'iberia 1999', 'kups kuopio':'kups', 'sint truidense':'st truiden',
    'hajduk split':'hajduk', 'fc nordsjaelland':'nordsjaelland', 'agf aarhus':'aarhus',
    'fc thun':'thun', 'mjallby aif':'mjallby', 'pafos fc':'pafos',
    'kf egnatia':'egnatia', 'fk kauno zalgiris':'kauno zalgiris',
}
SPORTBET_NAMES = {
    'sabah fk':'sabah fc', 'sporting cp':'sporting', 'bayern munchen':'bayern',
    'arsenal fc':'arsenal', 'cs universitatea craiova':'univ craiova',
    'olympiacos piraeus':'olympiakos', 'fc ararat armenia':'ararat armenia',
    'inter club de escaldes':'inter escaldes', 'fc midtjylland':'midtjylland',
    'sporting braga':'braga', 'sl benfica':'benfica', 'ofi':'ofi crete',
    'rb salzburg':'salzburg', 'sint truiden':'st truiden', 'kaa gent':'gent',
    'as monaco':'monaco', 'egnatia rrogozhine':'egnatia', 'arca corum fk':'corum',
    'amed sk':'amedspor', 'erzurumspor fk':'erzurumspor', 'caykur rizespor':'rizespor',
    'istanbul basaksehir':'basaksehir', 'gaziantep fk':'gaziantep',
    'athletic club':'athletic bilbao', 'bayer 04 leverkusen':'bayer leverkusen',
}


def results_name(name):
    name = unicodedata.normalize('NFKD', unescape(name).lower())
    name = ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in name if not unicodedata.combining(c))))
    return RESULTS_ALIASES.get(name,name)


def results_fixtures(html):
    for record in re.finditer(r'AA÷([a-zA-Z0-9]{8})¬([^~]{1,2500})',html):
        fields = dict(re.findall(r'(?:^|¬)([A-Z]+)÷([^¬]+)',record[2]))
        if not all(key in fields for key in ('AD','AE','AF','PX','PY')):
            continue
        if not re.fullmatch(r'\d{10}',fields['AD']) or not all(re.fullmatch(r'[a-zA-Z0-9]{8}',fields[k]) for k in ('PX','PY')):
            continue
        yield dict(id=f'rezultati:{record[1]}', start=int(fields['AD'])*1000,
                   home=unescape(fields['AE']), away=unescape(fields['AF']),
                   rezultati=dict(event=record[1], home=fields['PX'], away=fields['PY']))


def fixture_key(match):
    return match['start'], results_name(match['home']), results_name(match['away'])


def link_rezultati(fixtures, start, end):
    schedule = []
    for index in sorted({match['league'] for match in fixtures}.union(SCHEDULE_LEAGUES)):
        league = RESULTS_LEAGUES[index]
        try:
            html = fetch(f'https://www.rezultati.com/nogomet/{league}/raspored/')
        except OSError as error:
            print(f'Rezultati.com {league}: {error}')
            continue
        records = {}
        for record in results_fixtures(html):
            records.setdefault(fixture_key(record), {})[record['id']] = record
        listed = set()
        for match in fixtures:
            if match['league'] != index:
                continue
            key = fixture_key(match)
            listed.add(key)
            candidates = records.get(key, {})
            if len(candidates) == 1:
                match['rezultati'] = next(iter(candidates.values()))['rezultati']
        if index in SCHEDULE_LEAGUES:
            for key, candidates in records.items():
                if key in listed or not start <= key[0] < end or len(candidates) != 1:
                    continue
                record = next(iter(candidates.values()))
                schedule.append(dict(record, league=index))
    return schedule


def bet365_fixtures(html):
    for card in re.findall(r'<li class="fxt-Slide fs-FixtureContainer"([^>]*>.*?)</li>', html, re.S):
        event = re.search(r'\bdata-fixture-id="(\d+)"', card)
        kickoff = re.search(r'class="fxt-StartTime" data-utc="([^"]+)"', card)
        teams = re.findall(r'<span class="fxt-teamNameWithKit">([^<]+)</span>', card)
        if not event or not kickoff or len(teams) != 2:
            continue
        prices = {}
        for button in re.findall(r'<button\b[^>]*\bclass="fxt-Odd"[^>]*>.*?</button>', card, re.S):
            if f'data-item-id="{event[1]}"' not in button or 'data-item-category3="Full Time Result"' not in button:
                continue
            market = re.search(r'<span>([1X2])</span>', button)
            price = re.search(r'data-item-odds="(\d+(?:\.\d{1,4})?)"', button)
            if market and price and float(price[1]) > 1:
                prices[market[1]] = float(price[1])
        if prices.keys() != {'1','X','2'}:
            continue
        start = datetime.fromisoformat(kickoff[1])
        names = [results_name(team.strip()) for team in teams]
        yield (milliseconds(start), *(BET365_NAMES.get(name, name) for name in names)), [
            prices[label] for label in ('1','X','2')
        ]


def link_bet365(schedule, end):
    for code, slug in BET365_PAGES.items():
        index = LEAGUES.index(code)
        fixtures = [match for match in schedule if match['league'] == index and match['start'] < end]
        if not fixtures:
            continue
        url = BET365_HUB + slug
        odds = {}
        try:
            for key, prices in bet365_fixtures(fetch(url)):
                odds.setdefault(key, []).append(prices)
        except (OSError, ValueError) as error:
            print(f'bet365 {code}: {error}')
            continue
        for match in fixtures:
            candidates = odds.get(fixture_key(match), [])
            if len(candidates) == 1:
                match.update(prices=[*candidates[0], None, None, None], source=url)


def sportbet_key(match):
    start, home, away = fixture_key(match)
    return (start, *(SPORTBET_NAMES.get(team, BET365_NAMES.get(team, team)) for team in (home, away)))


def fetch_sportbet_event(url):
    try:
        return sportbet.fixture(fetch(url), url)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f'Sportbet.one {url}: {error}')
        return None


def link_sportbet(offer_matches, now, end):
    first, last = milliseconds(now), milliseconds(end)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for code, path in sportbet.LEAGUE_PATHS.items():
            index = LEAGUES.index(code)
            fixtures = [match for match in offer_matches if match['league'] == index and first <= match['start'] < last]
            if not fixtures:
                continue
            try:
                urls = sportbet.event_urls(fetch(sportbet.ROOT + path), path)
            except OSError as error:
                print(f'Sportbet.one {code}: {error}')
                continue

            odds = {}
            for quote in pool.map(fetch_sportbet_event, urls):
                if quote and first <= quote['start'] < last:
                    odds.setdefault(sportbet_key(quote), []).append(quote)

            for match in fixtures:
                candidates = odds.get(sportbet_key(match), [])
                if len(candidates) != 1:
                    continue
                quote = candidates[0]
                if any(price is not None for price in quote['double_chance']):
                    match['double_chance'] = dict(source=quote['source'], prices=quote['double_chance'])
                if 'probabilities' in match:
                    continue
                existing = match.get('prices', [None]*6)
                prices = [price if primary is None else None for primary, price in zip(existing, quote['prices'])]
                if any(price is not None for price in prices):
                    match['backup'] = dict(source=quote['source'], prices=prices)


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


def collect_fixtures(start, end):
    fixtures = list(list_matches(fetch(SOURCE + '/sport/football'), start, end))
    present = {match['league'] for match in fixtures}
    for code in SCHEDULE_COMPETITIONS:
        index = LEAGUES.index(code)
        if index in present:
            continue
        url = f'{SOURCE}/sport/football?competition={code}'
        try:
            html = fetch(url)
            if 'No upcoming matches in the data right now' in html:
                print(f'FairXG {code}: no upcoming matches listed')
                continue
            extra = [match for match in list_matches(html, start, end) if match['league'] == index]
            fixtures.extend(extra)
        except (OSError, ValueError) as error:
            print(f'FairXG {code}: {error}')
    return fixtures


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
    fixtures = collect_fixtures(start, end)
    if len({match['id'] for match in fixtures}) != len(fixtures):
        raise ValueError('Duplicate fixtures in FairXG listing')
    for match in fixtures:
        add_markets(match, fetch(match['source']))
        clock.sleep(0.5)
    schedule = link_rezultati(fixtures, milliseconds(start), milliseconds(end))
    link_bet365(schedule, milliseconds(end))
    link_sportbet(fixtures + schedule, now, end)
    link_scores(fixtures)
    fixtures.sort(key=lambda fixture:(fixture['start'],fixture['league'],fixture['id']))
    schedule.sort(key=lambda fixture:(fixture['start'],fixture['league'],fixture['id']))
    snapshot = dict(start=milliseconds(start), end=milliseconds(end), matches=fixtures,
                    schedule=schedule,
                    source='FairXG', generated_at=datetime.now(timezone.utc).isoformat())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temp = args.output.with_suffix('.tmp')
    temp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temp.replace(args.output)
    print(f'{start.isoformat()} → {end.isoformat()}: {len(fixtures)} matches; {sum("rezultati" in m for m in fixtures)} Rezultati.com, {sum("scoreboard" in m for m in fixtures)} ESPN')
    print(f'New league schedule: {len(schedule)} fixtures, {sum("prices" in match for match in schedule)} with bet365 odds, '
          f'{sum("backup" in match for match in schedule)} with Sportbet.one odds')
    print(f'Double chance: {sum("double_chance" in match for match in fixtures + schedule)} fixtures')


if __name__ == '__main__':
    main()
