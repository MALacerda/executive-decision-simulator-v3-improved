"""Pure, deterministic calculations. No screens, no saved state.

Same inputs -> same outputs, always. Nothing here ranks options or tells the
executive what to do: it measures, flags what is still open, and stops there.
"""
import re

from .catalog import (
    ADVERSE, CHALLENGED, COST_KINDS, DIMENSIONS, ESTIMATED, FAVORABLE, FUNDING_MODES, KNOWN,
    ON_TARGET, QUALITATIVE, READING_WPM, STATUSES, SUPPORTED, UNRESOLVED,
)


def money(x):
    """$k in plain text; a loss reads -$32k."""
    sign = '-' if x < 0 else ''
    return f'{sign}${abs(x):,.0f}k' if float(x).is_integer() else f'{sign}${abs(x):,.1f}k'


# ---------- diagnose ----------
def variance(expected, actual, higher_is_better=True):
    delta = actual - expected
    if abs(delta) < 1e-9:
        signal = ON_TARGET
    elif (delta > 0) == higher_is_better:
        signal = FAVORABLE
    else:
        signal = ADVERSE
    pct = round(100 * delta / abs(expected), 1) if expected else None  # no % against a zero plan
    return {'variance': round(delta, 2), 'variance_pct': pct, 'signal': signal}


def metric_rows(metrics):
    rows = []
    for m in metrics:
        v = variance(m['expected'], m['actual'], m['higher_is_better'])
        rows.append({**m, **v})
    return rows


# ---------- explore ----------
def break_even(option):
    """Share of the planned benefit needed to pay back the investment, in %. None without a benefit."""
    return round(100 * option['investment'] / option['benefit'], 0) if option['benefit'] else None


def option_rows(options, benefit_factor=1.0, downside_factor=1.0):
    """Options under a stress scenario. Facts only - no score, no ranking."""
    rows = []
    for o in options:
        benefit = round(o['benefit'] * benefit_factor, 1)
        rows.append({
            'id': o['id'],
            'Option': o['name'],
            'Funding': o['funding'],
            'Investment ($k)': o['investment'],
            'Benefit ($k)': benefit,
            'Net upside ($k)': round(benefit - o['investment'], 1),
            'Downside ($k)': round(o['downside'] * downside_factor, 1),
            'Months': o['months'],
            'Break-even (%)': break_even(o),
        })
    return rows


# ---------- reality check ----------
def condition_status(conditions):
    """Where the conditions stand. Describes; does not decide.

    Returns (headline, detail, blockers) where blockers are critical conditions
    that are not yet supported.
    """
    if not conditions:
        return 'No conditions recorded', 'Add what must be true for the plan to work.', []
    blockers = [c for c in conditions if c['critical'] and c['status'] != SUPPORTED]
    challenged = [c for c in conditions if c['status'] == CHALLENGED and not c['critical']]
    unresolved = [c for c in conditions if c['status'] == UNRESOLVED and not c['critical']]
    if blockers:
        detail = '; '.join(f"{c['statement']} ({c['status'].lower()})" for c in blockers)
        return 'Blocked', f'Blocked by: {detail}', blockers
    if challenged or unresolved:
        return 'Open items', (f'{len(unresolved)} unresolved, {len(challenged)} challenged '
                              '- none marked critical'), []
    return 'All stated conditions supported', 'Every condition you listed is marked Supported.', []


# ---------- costs ----------
def cost_summary(costs):
    """(known total, estimated low, estimated high, names not quantified)"""
    known = sum(c['low'] or 0 for c in costs if c['kind'] == KNOWN)
    low = sum(c['low'] or 0 for c in costs if c['kind'] == ESTIMATED)
    high = sum(c['high'] if c['high'] is not None else (c['low'] or 0)
               for c in costs if c['kind'] == ESTIMATED)
    qualitative = [c['name'] for c in costs if c['kind'] == QUALITATIVE]
    return known, low, high, qualitative


def reading_minutes(text):
    return len(text.split()) / READING_WPM


# ---------- scratch pad ----------
_PREFIXES = {
    'problem': ('problem', 'issue', 'challenge'),
    'objective': ('objective', 'goal'),
    'approach': ('approach', 'thesis', 'idea', 'solution'),
    'concerns': ('concern', 'concerns', 'risk', 'risks'),
    'metric': ('metric',),
    'option': ('option',),
    'condition': ('condition', 'must be true'),
    'cost': ('cost',),
}
_NUMBER = re.compile(r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)')
_THOUSANDS = re.compile(r'[+-]?[1-9]\d{0,2}[.,]\d{3}')  # 1,200 or 1.200: 1200, or 1.2? Never guess.


def _num(text):
    """A plain number with a dot or comma for decimals. Anything doubtful is refused, never guessed."""
    text = text.strip()
    if not _NUMBER.fullmatch(text) or _THOUSANDS.fullmatch(text):
        raise ValueError(f'not a clear number: {text}')
    return float(text.replace(',', '.'))


def _amounts(text, most):
    """The amounts in a cost line ("20", "$20k", "40-60"): at least one, and no more than `most`."""
    if re.search(r"\d[\s'’]+\d", text) or re.search(r'\d\s*(?:m|mm|mi|mn|million)\b', text, re.I):
        raise ValueError(f'not a clear amount in $k: {text}')  # "1 200", "2m"
    nums = [_num(x) for x in re.findall(r'\d+(?:[.,]\d+)*', text)]  # "40-60" is a range, not -60
    if not 1 <= len(nums) <= most:
        raise ValueError(f'expected at most {most} amount(s): {text}')
    return nums


def _split_parts(text):
    return [p.strip() for p in text.split('|')]


def parse_notes(text):
    """Turn prefixed note lines into model items. Lines it can't read are listed, never guessed.

    'unclear' lists the unread lines that did start with a known prefix, e.g. an option with 1,200.

    Recognised lines (prefix is case-insensitive, money in $k):
      Idea: name, cost 30, benefit 75, downside 40, 1 month     Must be true (critical): statement
      Problem: / Objective: / Approach: / Concerns: a; b
      Metric: name | expected | actual | higher or lower
      Option: name | investment | benefit | downside | months | funding (optional)
      Condition [Internal|External|Stakeholder] (Critical) (Supported|Unresolved|Challenged): statement
      Cost: name | known | 20     Cost: name | estimated | 40-60     Cost: name | qualitative
    """
    out = {'problem': None, 'objective': None, 'approach': None, 'concerns': [],
           'metrics': [], 'options': [], 'conditions': [], 'costs': [], 'unread': [], 'unclear': [], 'needs': {}}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        head, sep, body = line.partition(':')
        word = re.sub(r'[\[(].*', '', head).strip().lower()
        kind = next((k for k, words in _PREFIXES.items() if word in words), None) if sep else None
        body = body.strip()
        try:
            if word == 'idea' and body:  # with figures it is an option to test; without, it is the thesis
                item = _parse_idea(body)
                kind = 'option' if item else kind
                item = item or body
            else:
                item = _parse_item(kind, head.lower(), body) if kind and body else None
        except IncompleteIdea as e:
            item = None
            out['needs'][line] = str(e)
        except (ValueError, IndexError):
            item = None
        if item is None:
            out['unread'].append(line)
            if kind and body:  # it was meant for the model, so the screen should say it was not added
                out['unclear'].append(line)
        elif kind in ('problem', 'objective', 'approach'):
            out[kind] = item
        elif kind == 'concerns':
            out['concerns'] += item
        else:
            out[kind + 's'].append(item)
    return out


class IncompleteIdea(ValueError):
    """An idea with some figures but not all: the message says what is missing or unclear."""


_IDEA_LABELS = {'cost': r'costs?|invest(?:ment)?|spend', 'benefit': r'benefits?|gains?|returns?',
                'downside': r'downside|loss|lose'}
_FIGURE = r"\$?\s*(\d+(?:[.,]\d+)*)(?![\d'’]|\s+\d)\s*k?(?![a-z\d])"


def _parse_idea(text):
    """An idea in plain words: "Faster delivery, cost 30, benefit 75, downside 40, 1 month".

    Returns None when the line holds no figures at all. Never fills in a figure that is not there.
    """
    found, first, seen = {}, len(text), False
    for name, words in _IDEA_LABELS.items():
        label = rf'\b(?:{words})\s*(?:of|is|:|=)?\s*'
        mentions = list(re.finditer(label + r'(?=\$?\s*\d)', text, re.I))
        if mentions:
            seen, first = True, min(first, mentions[0].start())
        hits = list(re.finditer(label + _FIGURE, text, re.I))
        if len(mentions) == 1 and len(hits) == 1:
            try:
                found[name] = _num(hits[0].group(1))
            except ValueError:
                pass
    months = list(re.finditer(r'(?<![\d.,])(\d+)\s*months?\b', text, re.I))
    if months and seen:
        first = min(first, months[0].start())
    if len(months) == 1:
        found['months'] = int(months[0].group(1))
    if not seen:
        return None
    name = re.sub(r'\b(?:in|over|for|takes?|within)\s*$', '', text[:first], flags=re.I).strip(' ,;:|.-–')
    missing = [x for x in ('cost', 'benefit', 'downside', 'months') if x not in found]
    if not name:
        missing.insert(0, 'a name before the figures')
    if missing:
        raise IncompleteIdea('missing or unclear: ' + ', '.join(missing))
    return dict(name=name, investment=found['cost'], benefit=found['benefit'], downside=found['downside'],
                months=found['months'], funding=FUNDING_MODES[0])


def _parse_item(kind, head, body):
    if kind in ('problem', 'objective', 'approach'):
        return body
    if kind == 'concerns':
        return [x.strip(' .-') for x in re.split(r'[;•]', body) if x.strip(' .-')]
    if kind == 'metric':
        p = _split_parts(body)
        lower = len(p) > 3 and p[3].lower().startswith('lower')
        return dict(name=p[0], expected=_num(p[1]), actual=_num(p[2]), higher_is_better=not lower)
    if kind == 'option':
        p = _split_parts(body)
        funding = next((f for f in FUNDING_MODES if len(p) > 5 and f.lower() == p[5].lower()), FUNDING_MODES[0])
        months = _num(p[4])
        if months != int(months):
            raise ValueError('months must be a whole number')  # left as a free note, never rounded
        return dict(name=p[0], investment=_num(p[1]), benefit=_num(p[2]), downside=_num(p[3]),
                    months=int(months), funding=funding)
    if kind == 'condition':
        tags = re.findall(r'[\[(]([^\])]+)[\])]', head)
        tags = [t.strip().lower() for t in tags]
        dimension = next((d for d in DIMENSIONS if d.lower() in tags), 'Internal')
        status = next((s for s in STATUSES if s.lower() in tags), UNRESOLVED)
        return dict(dimension=dimension, statement=body, status=status, critical='critical' in tags,
                    action='', owner='', due='')
    if kind == 'cost':
        p = _split_parts(body)
        ck = next((k for k in COST_KINDS if k.lower() == p[1].lower()), None)
        if ck is None:
            raise ValueError(f'unknown certainty: {p[1]}')
        if ck == QUALITATIVE:
            return dict(name=p[0], kind=ck, low=None, high=None)
        nums = _amounts(p[2], most=2 if ck == ESTIMATED else 1)
        low, high = nums[0], nums[-1]
        return dict(name=p[0], kind=ck, low=min(low, high), high=max(low, high))
    return None
