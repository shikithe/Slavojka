"""Read pre-match prices from Sportbet.one's public event pages."""
from datetime import datetime
from html import unescape
import json
import re

ROOT = 'https://sportbet.one'
LEAGUE_PATHS = {
    'E0':'/sports/soccer/england/premier-league',
    'SP1':'/sports/soccer/spain/laliga',
    'D1':'/sports/soccer/germany/bundesliga',
    'I1':'/sports/soccer/italy/serie-a',
    'F1':'/sports/soccer/france/ligue-1',
    'N1':'/sports/soccer/netherlands/eredivisie',
    'B1':'/sports/soccer/belgium/pro-league',
    'SC0':'/sports/soccer/scotland/premiership',
    'POL':'/sports/soccer/poland/ekstraklasa',
    'CL':'/sports/soccer/uefa-champions-league',
    'EL':'/sports/soccer/uefa-europa-league',
    'ECL':'/sports/soccer/uefa-conference-league',
    'T1':'/sports/soccer/turkey/super-league',
    'SWE':'/sports/soccer/sweden/allsvenskan',
    'NOR':'/sports/soccer/norway/eliteserien',
    'D2':'/sports/soccer/germany/bundesliga-2',
    'E1':'/sports/soccer/england/championship',
    'SRB':'/sports/soccer/serbia/super-liga',
    'AUT':'/sports/soccer/austria/bundesliga',
    'SWZ':'/sports/soccer/switzerland/super-league',
    'P1':'/sports/soccer/portugal/primeira-liga',
}


def event_urls(html, path):
    links = re.findall(r'href="(' + re.escape(path) + r'/[a-z0-9/-]+-\d+)"', html)
    return [ROOT + link for link in dict.fromkeys(links)]


def market(html, title):
    pattern = (r'<!-- -->' + re.escape(title) +
               r'</div><div data-slot="accordion-body"[^>]*>(.*?)(?=<div data-slot="accordion-header")')
    sections = re.findall(pattern, html, re.S)
    return sections[0] if len(sections) == 1 else ''


def span_text(html, slot, legacy_class):
    match = re.search(r'<span\b[^>]*\bdata-slot="' + slot + r'"[^>]*>([^<]+)', html)
    if not match:
        match = re.search(r'<span\b[^>]*\bclass="[^"]*\b' + legacy_class + r'\b[^"]*"[^>]*>([^<]+)', html)
    return unescape(match[1]).strip() if match else ''


def selections(html):
    choices = []
    for attributes, content in re.findall(r'<button\b([^>]*)>(.*?)</button>', html, re.S):
        if 'data-slot="odds-button"' not in attributes and 'class="bet-button ' not in attributes:
            continue
        name = span_text(content, 'odds-button-label', 'text-bet-name')
        raw = span_text(content, 'odds-button-price', 'bet-odd-text')
        price = float(raw) if re.fullmatch(r'\d{1,6}(?:\.\d{1,3})?', raw) else None
        disabled = re.search(r'\s(?:disabled(?:\s|=|$)|aria-disabled="true")', attributes)
        choices.append((name, price if not disabled and price is not None and price > 1 else None))
    return choices


def over_goals(html):
    totals = market(html, 'Total')
    header = re.search(r'>Over</div>\s*<div[^>]*>Under</div>', totals)
    if not header:
        return {}
    prices = {}
    rows = re.findall(
        r'<div class="flex">\s*(<button\b[^>]*>.*?</button>)\s*(<button\b[^>]*>.*?</button>)\s*</div>',
        totals[header.end():], re.S)
    for over, under in rows:
        first, second = selections(over), selections(under)
        if len(first) == len(second) == 1 and first[0][0] == second[0][0]:
            line, price = first[0]
            prices[line] = price if line not in prices else None
    return prices


def double_chance(html, home, away):
    choices = selections(market(html, 'Double Chance'))
    prices = []
    for team in (home, away):
        matches = [price for name, price in choices
                   if frozenset(name.split(' | ')) == {team, 'Draw'}]
        prices.append(matches[0] if len(matches) == 1 else None)
    return prices


def event_details(html):
    pattern = r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>'
    for raw in re.findall(pattern, html, re.S):
        details = json.loads(raw)
        if isinstance(details, dict) and details.get('@type') == 'SportsEvent':
            return details
    return {}


def fixture(html, url):
    event = event_details(html)
    if event.get('url') != url or event.get('eventStatus') != 'https://schema.org/EventScheduled':
        return None
    teams = [team.get('name') for team in event.get('competitor', [])]
    if len(teams) != 2 or not all(isinstance(name, str) and name for name in teams):
        return None
    home, away = teams
    start = datetime.fromisoformat(event['startDate'])
    if start.tzinfo is None:
        return None

    result = selections(market(html, '1x2'))
    full_time = [price for _, price in result] if [name for name,_ in result] == [home, 'Draw', away] else [None]*3
    both = selections(market(html, 'Both Teams to Score'))
    gg = both[0][1] if [name for name,_ in both] == ['Yes','No'] else None
    totals = over_goals(html)
    return dict(start=int(start.timestamp()*1000), home=home, away=away, source=url,
                prices=full_time+[gg, totals.get('2.5'), totals.get('1.5')],
                double_chance=double_chance(html, home, away))
