"""The company's own numbers: consolidated from an Excel file, replaced or completed by the executive's experience.

The file is a plain list: Month | Line | Item | Amount ($k). Nothing is guessed: a row that cannot be read
stops the import and is named. The comparison states sizes ("10% of your cash"); it never gives a verdict.
"""
import re
from datetime import date, datetime

SALES, COST, OVERHEADS, CASH = LINES = ('Sales', 'Cost of sales', 'Overheads', 'Cash')
COLUMNS = ('Month', 'Line', 'Item', 'Amount ($k)')
MAX_BYTES, MAX_ROWS, MAX_ITEMS = 5_000_000, 50_000, 60
MONTHS = ('January February March April May June July August September October November December').split()


class FileProblem(ValueError):
    """Why the file was not read, in words the executive can act on."""


# ---------- reading the file ----------
def _month(x):
    """Months are counted as year * 12 + month, so periods are simple arithmetic."""
    if isinstance(x, (date, datetime)):
        return x.year * 12 + x.month - 1
    m = re.fullmatch(r'\s*(\d{4})-(\d{1,2})\s*', str(x or ''))
    if m and 1 <= int(m[2]) <= 12:
        return int(m[1]) * 12 + int(m[2]) - 1
    raise ValueError(f'the month "{x}" is not a date or text such as 2026-11')


def _name(month):
    return f'{MONTHS[month % 12]} {month // 12}'


def _row(values):
    month, line, item, amount = values
    found = next((n for n in LINES if n.lower() == str(line or '').strip().lower()), None)
    if found is None:
        raise ValueError(f'the line "{line or ""}" is not one of {", ".join(LINES)}')
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount != amount:
        raise ValueError('the amount is not a number')
    if found in (COST, OVERHEADS) and amount < 0:
        raise ValueError('costs must be positive numbers')
    return _month(month), found, str(item or 'Not specified').strip()[:80], float(amount)


def read_workbook(source, name, sample=False):
    """Consolidate an .xlsx file (path or file object). Raises FileProblem when anything cannot be read."""
    from openpyxl import load_workbook
    try:
        book = load_workbook(source, read_only=True, data_only=True)
    except Exception:
        raise FileProblem('This is not an Excel .xlsx file.') from None
    try:
        sheet = book['Data'] if 'Data' in book.sheetnames else book.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        heads = [str(h or '').strip().lower() for h in next(rows, ())]
        missing = [c for c in COLUMNS if c.lower() not in heads]
        if missing:
            raise FileProblem(f'The first row must hold the headings {", ".join(COLUMNS)}. Missing: {", ".join(missing)}.')
        where = [heads.index(c.lower()) for c in COLUMNS]
        good, bad = [], []
        for n, values in enumerate(rows, 2):
            if n > MAX_ROWS:
                raise FileProblem(f'The file has more than {MAX_ROWS:,} rows. Add them up by month first.')
            picked = [values[i] if i < len(values) else None for i in where]
            if all(v is None for v in picked):
                continue
            try:
                good.append(_row(picked))
            except ValueError as e:
                bad.append(f'Row {n}: {e}.')
    finally:
        book.close()
    if bad:
        raise FileProblem(' '.join(bad[:5]) + (f' And {len(bad) - 5} more rows.' if len(bad) > 5 else ''))
    if not good:
        raise FileProblem('The file has headings but no rows.')
    return consolidate(good, name, sample)


def consolidate(rows, name, sample=False):
    """Rows -> totals for the last 12 months (or fewer, and it says so) beside the 12 months before."""
    last = max(r[0] for r in rows)
    first = max(min(r[0] for r in rows), last - 11)
    n = last - first + 1
    earlier = min(r[0] for r in rows) <= last - 23
    have = {(m, line) for m, line, _, _ in rows}

    def total(line, a, b, item=None):
        return round(sum(x for m, l, i, x in rows if l == line and a <= m <= b and item in (None, i)), 2)

    lines, notes = {}, []
    for line in LINES:
        if not any(r[1] == line for r in rows):
            notes.append(f'No {line.lower()} in the file.')
            continue
        if line == CASH:
            if (last, CASH) not in have:
                notes.append(f'No cash balance for {_name(last)}.')
                continue
            lines[CASH] = {'now': total(CASH, last, last),
                           'before': total(CASH, last - 12, last - 12) if (last - 12, CASH) in have else None}
            continue
        gaps = [m for m in range(first, last + 1) if (m, line) not in have]
        if gaps:
            notes.append(f'{line}: nothing for {", ".join(_name(m) for m in gaps[:3])}{" and others" if len(gaps) > 3 else ""}.')
        full = earlier and all((m, line) in have for m in range(last - 23, last - 11))
        lines[line] = {'now': total(line, first, last), 'before': total(line, last - 23, last - 12) if full else None}
    if n < 12:
        notes.append(f'Only {n} months in the file, so this is not a full year.')
    items = []
    for line, item in dict.fromkeys((r[1], r[2]) for r in rows if r[1] != CASH):
        items.append({'line': line, 'item': item, 'now': total(line, first, last, item),
                      'before': total(line, last - 23, last - 12, item) if lines[line]['before'] is not None else None})
    items.sort(key=lambda i: (LINES.index(i['line']), -i['now']))
    return {'source': name, 'sample': bool(sample), 'period': f'{n} months to {_name(last)}', 'lines': lines,
            'items': items[:MAX_ITEMS], 'notes': notes}


def clean(raw):
    """Company numbers from a saved workspace, re-checked. None when there is nothing usable."""
    def num(x):
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e12 else None
    if not isinstance(raw, dict) or not isinstance(raw.get('lines'), dict):
        return None
    lines = {k: {'now': num(v.get('now')), 'before': num(v.get('before'))} for k, v in raw['lines'].items()
             if k in LINES and isinstance(v, dict) and num(v.get('now')) is not None}
    items = [{'line': i['line'], 'item': str(i.get('item', ''))[:80], 'now': num(i['now']), 'before': num(i.get('before'))}
             for i in raw.get('items') or [] if isinstance(i, dict) and i.get('line') in LINES and num(i.get('now')) is not None]
    return {'source': str(raw.get('source', ''))[:120], 'sample': raw.get('sample') is True,
            'period': str(raw.get('period', ''))[:60], 'lines': lines, 'items': items[:MAX_ITEMS],
            'notes': [str(n)[:200] for n in raw.get('notes') or []][:10]}


# ---------- the figures in use ----------
def figures(company, own):
    """{line: amount in use}, plus 'Costs' (cost of sales and overheads) and 'Profit'. The executive's own figure wins over the file. None if unknown."""
    out = {line: own.get(line, (company or {}).get('lines', {}).get(line, {}).get('now')) for line in LINES}
    parts = [out[x] for x in (SALES, COST, OVERHEADS)]
    out['Costs'] = None if None in parts[1:] else round(parts[1] + parts[2], 2)
    out['Profit'] = None if None in parts else round(parts[0] - parts[1] - parts[2], 2)
    return out


def share(part, whole):
    """part as a % of whole; None when there is nothing sensible to compare with."""
    return None if whole is None or whole <= 0 else 100 * part / whole


def compare(option, fig):
    """One option (after the stress test) beside the company's figures."""
    invest, benefit, down = option['Investment ($k)'], option['Benefit ($k)'], option['Downside ($k)']
    return {'Option': option['Option'],
            'invest_cash': share(invest, fig[CASH]), 'benefit_sales': share(benefit, fig[SALES]),
            'benefit_profit': share(benefit, fig['Profit']), 'downside_profit': share(down, fig['Profit']),
            'cash_left': None if fig[CASH] is None else round(fig[CASH] - invest - down, 1)}


def _pct(x):
    return f'{x:.0f}%' if x >= 10 else f'{x:.1f}%'


def what_it_takes(option, fig, items, sales_moved, money):
    """What the business would have to do for the benefit to come true: sell more, or spend less."""
    benefit, sales, cost = option['Benefit ($k)'], fig[SALES], fig[COST]
    if not benefit or not sales or sales <= 0 or cost is None or cost >= sales:
        return []
    margin = 1 - cost / sales
    extra = round(benefit / margin)
    text = (f'To earn {money(benefit)} more profit at your {_pct(100 * margin)} gross margin, you need about '
            f'{money(extra)} of extra sales, {_pct(share(extra, sales))} more than today')
    if share(benefit, fig['Costs']) is not None:
        text += f", or {_pct(share(benefit, fig['Costs']))} off your costs"
    out = [(text + '.', False)]
    if sales_moved:
        out.append((f"In the last 12 months, sales went {'up' if sales_moved > 0 else 'down'} {_pct(abs(sales_moved))}.", False))
    for i in _named(option['Option'], [i for i in items if i['line'] == SALES and i['now'] > 0]):
        part = share(extra, i['now'])
        out.append((f"If it all comes from {i['item']}, they would have to buy {_pct(part)} more.", part > 100))
    return out


def sense_lines(option, fig, items=(), money=str, sales_moved=None):
    """Facts that let the executive ask "does this make sense?". [(text, stands out?)]"""
    c, out = compare(option, fig), []
    if c['invest_cash'] is not None:
        out.append((f"The investment is {_pct(c['invest_cash'])} of the cash you have.", c['invest_cash'] > 100))
    if c['benefit_profit'] is not None:
        out.append((f"The benefit equals {_pct(c['benefit_profit'])} of your operating profit"
                    + (f" and {_pct(c['benefit_sales'])} of your sales." if c['benefit_sales'] is not None else '.'),
                    c['benefit_profit'] > 100))
        out.append((f"The downside would take {_pct(c['downside_profit'])} of your operating profit.",
                    c['downside_profit'] > 100))
    else:
        if c['benefit_sales'] is not None:
            out.append((f"The benefit equals {_pct(c['benefit_sales'])} of your sales.", c['benefit_sales'] > 100))
        if fig['Profit'] is not None:
            out.append((f"Your operating profit is {money(fig['Profit'])}, so there is no profit to compare with.", True))
    out += what_it_takes(option, fig, items, sales_moved, money)
    if c['cash_left'] is not None:
        left = c['cash_left']
        out.append(('If the investment is lost and the downside happens, '
                    + (f'{money(left)} of cash is left.' if left >= 0 else f'you are {money(-left)} short of cash.'),
                    left < 0))
    return out + named_items(option['Option'], fig, items, money)


def _named(text, items):
    """The items of the file that the text mentions, as whole words."""
    return [i for i in items if re.search(rf"(?<!\w){re.escape(i['item'])}(?!\w)", text, re.I)]


def named_items(text, fig, items, money=str):
    """Facts about each client, product or cost of the file that the text names."""
    out = []
    for i in _named(text, items):
        of_line = share(i['now'], fig[i['line']])
        moved = share(i['now'] - i['before'], i['before']) if i['before'] else None
        out.append((f"{i['item']} is {money(i['now'])} of {i['line'].lower()}"
                    + (f' ({_pct(of_line)})' if of_line is not None else '')
                    + (f", {'up' if moved > 0 else 'down'} {_pct(abs(moved))} on the 12 months before" if moved else '')
                    + '.', False))
    return out


def cost_lines(costs, option, fig, items=(), money=str):
    """The cost items of an idea beside its own investment and the company's costs, profit and cash."""
    from .engine import cost_summary
    known, low, high, open_ = cost_summary(costs)
    out = []
    if known + high:
        least, most = known + low, known + high
        size = money(most) if least == most else f'{money(least)} to {money(most)}'
        out.append((f'The cost items add up to {size}.', False))
        if option:
            gap = round(least - option['Investment ($k)'], 1)
            under = round(option['Investment ($k)'] - most, 1)
            name = f"the {money(option['Investment ($k)'])} investment assumed for {option['Option']}"
            out.append((f'That is at least {money(gap)} more than {name}.', True) if gap > 0 else
                       (f'That is {money(under)} less than {name}: is a cost missing?', True) if under > 0 else
                       (f'That fits {name}.', False))
        for key, words in (('Costs', "your company's yearly costs"), ('Profit', 'your operating profit'),
                           (CASH, 'the cash you have')):
            part = share(most, fig[key])
            if part is not None:
                out.append((f'At most, that is {_pct(part)} of {words} ({money(fig[key])}).', key != 'Costs' and part > 100))
    if open_:
        out.append((f'Not in these totals, because they have no amount yet: {", ".join(open_)}.', False))
    seen = named_items(' | '.join(c['name'] for c in costs), fig, [i for i in items if i['line'] != SALES], money)
    return out + seen if out else []
