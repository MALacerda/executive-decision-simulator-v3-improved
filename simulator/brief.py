"""The 3-minute working brief for one area: plain text, built only from what the executive entered.

It states facts and what is still open. It never says "go" or "no-go".
"""
from . import engine
from .catalog import ADVERSE, AREAS, BRIEF_MAX_MINUTES, FAVORABLE, WORK_PHASES

RULE = '=' * 64


_money = engine.money


def _pct(m):
    return f"{m['variance_pct']:+.1f}%" if m['variance_pct'] is not None else f"{m['variance']:+g}"


def _tagger(ws, kind, key='id'):
    """Marks rows that are still the starting example, so nobody reads them as the company's own figures."""
    ids = {r['id'] for r in ws.rows(kind) if ws.is_example(kind, r)}
    return lambda row: ' (example)' if row[key] in ids else ''


def _example_line(ws):
    n, total = ws.example_count()
    return f'{n} of {total} rows are still the starting example, marked (example).' if n else ''


def _company_source(ws):
    if not ws.company:
        return "the executive's own figures"
    return ws.company['source'] + (', with own figures' if ws.company_own else '')


def build_brief(ws):
    w = ws.work
    metrics = ws.metric_rows()
    m_tag, o_tag, c_tag = (_tagger(ws, k) for k in ('metrics', 'options', 'conditions'))
    adverse = [f"{m['name']}{m_tag(m)} ({_pct(m)})" for m in metrics if m['signal'] == ADVERSE]
    favorable = [f"{m['name']}{m_tag(m)} ({_pct(m)})" for m in metrics if m['signal'] == FAVORABLE]
    focus = ws.selected_row()
    headline, detail, _ = ws.condition_status()
    known, low, high, qualitative = ws.cost_summary()

    L = [
        f'3-MINUTE WORKING BRIEF - {ws.area.upper()}',
        'Experience proposes. Reality tests. You decide.',
        RULE,
    ]
    for label, value in (('Problem', w.problem), ('Objective', w.objective), ('Your thesis', w.approach)):
        L.append(f'{label + ":":<14}{value or "(not stated)"}')
    L += [f'{"Stress test:":<14}benefit {w.benefit_factor:.0%}, downside {w.downside_factor:.0%}', RULE, '']
    L += [x for x in (ws.decision_text(), _example_line(ws)) if x]

    L.append('WHAT IS HAPPENING')
    if not metrics:
        L.append('  No measures entered.')
    L.append(f"  Adverse:   {', '.join(adverse) or 'none'}")
    L.append(f"  Favorable: {', '.join(favorable) or 'none'}")

    L += ['', 'OPTIONS (after stress test; facts, not a ranking)']
    for r in ws.option_rows():
        mark = '>' if focus and r['id'] == focus['id'] else ' '
        L.append(f"  {mark} {r['Option']}{o_tag(r)} [{r['Funding']}]: invest {_money(r['Investment ($k)'])}, "
                 f"net upside {_money(r['Net upside ($k)'])}, downside {_money(r['Downside ($k)'])}, "
                 f"{r['Months']} mos")
    L.append(f"  Focus: {focus['Option'] if focus else 'none chosen (comparative view)'}")

    if ws.sense():
        L += ['', f'AGAINST COMPANY NUMBERS ({_company_source(ws)})'] + [f'  - {t}' for t, _ in ws.sense()]

    L += ['', 'WHAT MUST BE TRUE', f'  {detail}' if headline == 'Blocked' else f'  {headline}. {detail}']
    for c in ws.open_conditions():
        tag = ' [CRITICAL]' if c['critical'] else ''
        action = f" -> {c['action']}" if c['action'] else ' -> no action set'
        who = ', '.join(x for x in (c['owner'], c['due']) if x)
        L.append(f"  - {c['statement']}{c_tag(c)} ({c['status']}){tag}{action}{f' ({who})' if who else ''}")

    L += ['', 'COST EXPOSURE',
          f'  Known {_money(known)} | Estimated {_money(low)}-{_money(high)} | '
          f"Not quantified: {', '.join(qualitative) or 'none'}"]

    if w.concerns:
        L += ['', 'CONCERNS', '  ' + '; '.join(w.concerns)]

    L += ['', 'NOTES']
    skipped = []
    for phase in WORK_PHASES:
        note = ws.note(phase).strip()
        if phase not in w.visited:
            skipped.append(phase)
        elif note:
            L.append(f'  [{phase}] {note}')
    if all(not ws.note(p).strip() for p in WORK_PHASES if p in w.visited):
        L.append('  (no notes recorded)')
    if skipped:
        L.append(f"  Not examined: {', '.join(skipped)}")

    L += ['', 'Unverified inputs are not established facts. Skipped phases are not inferred.']
    return '\n'.join(L)


def brief_fits(text):
    """(minutes to read, within the 3-minute target?)"""
    minutes = engine.reading_minutes(text)
    return minutes, minutes <= BRIEF_MAX_MINUTES


# ---------- the same brief, typeset (on screen, and as a file to print or save as PDF) ----------
_STYLE = """
.bd { font-family: 'IBM Plex Sans', 'Segoe UI', Helvetica, Arial, sans-serif; color: #1B2333;
      font-size: 10.5pt; line-height: 1.45; font-variant-numeric: tabular-nums; max-width: 46rem; }
.bd h1, .bd h2, .bd .motto { font-family: 'IBM Plex Serif', Georgia, serif; }
.bd header { border-bottom: 2px solid #1B2A4A; padding-bottom: 8pt; margin-bottom: 12pt;
             display: flex; justify-content: space-between; align-items: flex-end; gap: 16pt; }
.bd .kind { color: #5B6577; font-size: 9pt; margin: 0 0 2pt; }
.bd h1 { font-size: 22pt; font-weight: 600; color: #1B2A4A; margin: 0; line-height: 1.1; }
.bd .motto { font-style: italic; color: #5B6577; font-size: 9.5pt; margin: 0; text-align: right; }
.bd h2 { font-size: 12pt; font-weight: 600; color: #1B2A4A; margin: 16pt 0 5pt; padding-bottom: 3pt;
         border-bottom: 1px solid #D6DBE3; break-after: avoid; }
.bd .gate { border-left: 4px solid #8A94A6; background: #F6F7F9; padding: 7pt 10pt; margin: 0 0 4pt; }
.bd .gate.blocked { border-color: #A8322D; background: #FBF1F0; }
.bd .gate.open { border-color: #9A6A12; background: #FCF6EA; }
.bd .gate.clear { border-color: #2F6E4F; background: #EEF5F1; }
.bd .gate b { font-weight: 600; }
.bd .gate.blocked b { color: #A8322D; } .bd .gate.open b { color: #9A6A12; } .bd .gate.clear b { color: #2F6E4F; }
.bd dl { display: grid; grid-template-columns: 7.5rem 1fr; gap: 3pt 10pt; margin: 0; }
.bd dt { color: #5B6577; } .bd dd { margin: 0; }
.bd .ns { color: #8A94A6; font-style: italic; }
.bd table { width: 100%; border-collapse: collapse; font-size: 9.5pt; }
.bd th { text-align: left; font-weight: 500; color: #5B6577; border-bottom: 1px solid #1B2A4A;
         padding: 3pt 6pt 3pt 0; }
.bd td { border-bottom: 1px solid #E3E7ED; padding: 4pt 6pt 4pt 0; vertical-align: top; }
.bd .num { text-align: right; white-space: nowrap; }
.bd .adv { color: #A8322D; } .bd .fav { color: #2F6E4F; }
.bd tr.focus td { font-weight: 600; } .bd tr.focus td:first-child::before { content: '▸ '; color: #1B2A4A; }
.bd .crit { color: #A8322D; font-weight: 600; font-size: 8.5pt; }
.bd td.who { white-space: nowrap; }
.bd .figs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10pt; }
.bd .figs small { display: block; color: #5B6577; font-size: 8.5pt; }
.bd .figs span { font-family: 'IBM Plex Serif', Georgia, serif; font-size: 15pt; color: #1B2A4A; }
.bd .note { color: #5B6577; font-size: 9pt; margin: 4pt 0 0; }
.bd .flag { margin: 0 0 6pt; font-size: 9.5pt; } .bd h2 .st { float: right; font-size: 9.5pt; }
.bd ul { margin: 0; padding-left: 14pt; } .bd li { margin: 1pt 0; }
.bd footer { margin-top: 18pt; padding-top: 6pt; border-top: 1px solid #D6DBE3; color: #5B6577; font-size: 8.5pt; }
"""

_PAGE = """
@page { size: A4; margin: 12mm 15mm 12mm; }
html { background: #F1F3F6; }
body { margin: 0; padding: 28px 0; }
.sheet { background: #fff; max-width: 210mm; margin: 0 auto; padding: 16mm; box-sizing: border-box;
         box-shadow: 0 1px 3px rgba(27,42,74,.12); }
.bd { max-width: none; }
@media print {
  html { background: #fff; } body { padding: 0; } .sheet { box-shadow: none; padding: 0; max-width: none; }
  .bd { font-size: 9.2pt; line-height: 1.34; }
  .bd header { margin-bottom: 8pt; } .bd h2 { margin: 10pt 0 3pt; font-size: 11pt; }
  .bd dl { gap: 1.5pt 10pt; } .bd .gate { padding: 5pt 9pt; }
  .bd td { padding: 2pt 6pt 2pt 0; } .bd table { font-size: 8.8pt; }
  .bd .figs span { font-size: 12.5pt; } .bd footer { margin-top: 7pt; padding-top: 4pt; }
  .bd .note { margin-top: 2pt; }
  .bd tr, .bd .gate { break-inside: avoid; }
}
"""


def _e(x):
    import html
    return html.escape(str(x))


def _gate_html(headline, detail, blockers):
    if blockers:
        items = ''.join(f"<li>{_e(c['statement'])} ({_e(c['status'].lower())})</li>" for c in blockers)
        n = len(blockers)
        return (f'<div class="gate blocked"><b>Blocked by {n} critical condition{"s" if n > 1 else ""}</b>'
                f'<ul>{items}</ul></div>')
    if headline == 'Open items':
        return f'<div class="gate open"><b>Open items.</b> {_e(detail)}</div>'
    if headline.startswith('All'):
        return f'<div class="gate clear"><b>{_e(headline)}.</b> {_e(detail)}</div>'
    return f'<div class="gate">{_e(detail)}</div>'


def build_brief_body(ws, date_text=''):
    """The brief as an HTML fragment wrapped in <div class="bd">. Same facts as build_brief."""
    w = ws.work
    metrics = ws.metric_rows()
    focus = ws.selected_row()
    headline, detail, blockers = ws.condition_status()
    known, low, high, qualitative = ws.cost_summary()

    def val(x):
        return _e(x) if x else '<span class="ns">Not stated</span>'

    m_tag, o_tag, c_tag = (_tagger(ws, k) for k in ('metrics', 'options', 'conditions'))
    H = ['<div class="bd"><header><div>',
         f'<p class="kind">Working brief{(" · " + _e(date_text)) if date_text else ""}</p>',
         f'<h1>{_e(ws.area)}</h1></div>',
         '<p class="motto">Experience proposes.<br>Reality tests. You decide.</p></header>',
         *(f'<p class="flag">{_e(x)}</p>' for x in (ws.decision_text(), _example_line(ws)) if x),
         _gate_html(headline, detail, blockers),
         '<h2>The question</h2><dl>',
         f'<dt>Problem</dt><dd>{val(w.problem)}</dd>',
         f'<dt>Objective</dt><dd>{val(w.objective)}</dd>',
         f'<dt>Your thesis</dt><dd>{val(w.approach)}</dd>']
    if w.concerns:
        H.append(f"<dt>Concerns</dt><dd>{'; '.join(_e(c) for c in w.concerns)}</dd>")
    H.append('</dl>')

    off = [m for m in metrics if m['signal'] in (ADVERSE, FAVORABLE)]
    H.append('<h2>What is happening</h2>')
    if off:
        H.append('<table><tr><th>Measure</th><th class="num">Plan</th><th class="num">Actual</th>'
                 '<th class="num">Gap</th><th>Signal</th></tr>')
        for m in sorted(off, key=lambda m: (m['signal'] != ADVERSE, -abs(m['variance_pct'] or 0))):
            cls = 'adv' if m['signal'] == ADVERSE else 'fav'
            H.append(f"<tr><td>{_e(m['name'] + m_tag(m))}</td><td class='num'>{m['expected']:g}</td>"
                     f"<td class='num'>{m['actual']:g}</td><td class='num {cls}'>{_e(_pct(m))}</td>"
                     f"<td class='{cls}'>{_e(m['signal'])}</td></tr>")
        H.append('</table>')
    else:
        H.append('<p>All measures are on target.</p>' if metrics else '<p class="ns">No measures entered.</p>')

    rows = ws.option_rows()
    H.append('<h2>Options</h2>')
    if rows:
        H.append('<table><tr><th>Option</th><th>Funding</th><th class="num">Invest</th>'
                 '<th class="num">Net upside</th><th class="num">Downside</th><th class="num">Months</th></tr>')
        for r in rows:
            cls = ' class="focus"' if focus and r['id'] == focus['id'] else ''
            H.append(f"<tr{cls}><td>{_e(r['Option'] + o_tag(r))}</td><td>{_e(r['Funding'])}</td>"
                     f"<td class='num'>{_money(r['Investment ($k)'])}</td>"
                     f"<td class='num'>{_money(r['Net upside ($k)'])}</td>"
                     f"<td class='num'>{_money(r['Downside ($k)'])}</td><td class='num'>{r['Months']}</td></tr>")
        H.append('</table>')
    H.append(f'<p class="note">After the stress test (benefit {w.benefit_factor:.0%}, downside '
             f'{w.downside_factor:.0%}). Facts, not a ranking. Focus: '
             f"{_e(focus['Option']) if focus else 'none chosen (comparative view)'}.</p>")

    if ws.sense():
        H.append('<h2>Against company numbers</h2><ul>' + ''.join(
            f'<li{" class=adv" if flag else ""}>{_e(t)}</li>' for t, flag in ws.sense())
            + f'</ul><p class="note">Source: {_e(_company_source(ws))}.</p>')

    open_c = sorted(ws.open_conditions(), key=lambda c: not c['critical'])  # critical first
    H.append('<h2>What must be true, and who acts</h2>')
    if open_c:
        H.append('<table><tr><th>Open condition</th><th>Status</th><th>Action</th><th>Owner, due</th></tr>')
        for c in open_c:
            crit = ' <span class="crit">Critical</span>' if c['critical'] else ''
            action = _e(c['action']) if c['action'] else '<span class="ns">No action set</span>'
            who = ', '.join(_e(x) for x in (c['owner'], c['due']) if x) or '<span class="ns">–</span>'
            H.append(f"<tr><td>{_e(c['statement'] + c_tag(c))}{crit}</td><td>{_e(c['status'])}</td>"
                     f"<td>{action}</td><td class='who'>{who}</td></tr>")
        H.append('</table>')
    else:
        H.append('<p>Every stated condition is marked Supported.</p>')

    H += ['<h2>Cost exposure</h2><div class="figs">',
          f'<div><small>Known</small><span>{_money(known)}</span></div>',
          f'<div><small>Estimated range</small><span>{_money(low)}–{_money(high)}</span></div>',
          f'<div><small>Not yet in dollars</small><span>{len(qualitative)}</span></div></div>']
    if qualitative:
        H.append(f"<p class='note'>Not yet in dollars: {_e(', '.join(qualitative))}</p>")

    notes = [(p, ws.note(p).strip()) for p in WORK_PHASES if p in w.visited and ws.note(p).strip()]
    skipped = [p for p in WORK_PHASES if p not in w.visited]
    H.append('<h2>Notes</h2>')
    if notes:
        H.append('<dl>' + ''.join(f'<dt>{_e(p[3:])}</dt><dd>{_e(n)}</dd>' for p, n in notes) + '</dl>')
    else:
        H.append('<p class="ns">No notes recorded.</p>')
    if skipped:
        H.append(f"<p class='note'>Not examined: {_e(', '.join(p[3:] for p in skipped))}.</p>")

    H.append('<footer>Unverified inputs are not established facts. Skipped phases are not inferred. '
             'This brief measures and compares; it does not decide.</footer></div>')
    return '\n'.join(H)


# ---------- the company brief: every area the executive worked on, in one 3-minute summary ----------
def _short(text, limit=70):
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + '…'


def summary_facts(ws):
    """[(area, status, status class, [(label, text)])] for the areas worked on. Untouched example rows are left out."""
    out = []
    for area in AREAS:
        if not ws.worked_on(area):
            continue
        a = ws.areas[area]
        conditions = ws.own_rows('conditions', area)
        headline, _, blockers = engine.condition_status(conditions)
        status = f'Blocked by {len(blockers)} critical' if blockers else headline
        cls = 'adv' if blockers else 'fav' if headline.startswith('All') else 'ns'
        # one line of context per area keeps six areas under 3 minutes; the rest is in the area brief
        lines = [(label, _short(x)) for label, x in (('Problem', a.problem), ('Result wanted', a.objective)) if x][:1]
        gaps = [m for m in engine.metric_rows(ws.own_rows('metrics', area)) if m['signal'] == ADVERSE]
        if gaps:
            worst = max(gaps, key=lambda m: abs(m['variance_pct'] or 0))
            more = f', and {len(gaps) - 1} more behind plan' if len(gaps) > 1 else ''
            lines.append(('Widest gap', f"{worst['name']} ({_pct(worst)}){more}"))
        focus, own = ws.selected_row(area), ws.own_rows('options', area)
        if focus is None and len(own) == 1:
            focus = next(r for r in ws.option_rows(area) if r['id'] == own[0]['id'])
        if focus:
            mark = '' if focus['id'] in {o['id'] for o in own} else ' (example)'
            stress = ('' if (a.benefit_factor, a.downside_factor) == (1, 1) else
                      f' (benefit at {a.benefit_factor:.0%}, downside at {a.downside_factor:.0%})')
            lines.append(('Option', f"{focus['Option']}{mark}: invest {_money(focus['Investment ($k)'])}, net upside "
                                    f"{_money(focus['Net upside ($k)'])}, downside {_money(focus['Downside ($k)'])}, "
                                    f"{focus['Months']} month{'' if focus['Months'] == 1 else 's'}{stress}"))
        elif own:
            lines.append(('Option', f'{len(own)} under test, none chosen'))
        costs = ws.own_rows('costs', area)
        if costs:
            lines.append(('Costs', _cost_text(costs)))
        if blockers:
            more = f'; and {len(blockers) - 1} more' if len(blockers) > 1 else ''
            lines.append(('Blocked by', '; '.join(_short(c['statement'], 80) for c in blockers[:1]) + more))
        acts = sorted((c for c in conditions if c['action'] and c['status'] != 'Supported'), key=lambda c: not c['critical'])
        if acts:
            who = lambda c: ', '.join(x for x in (c['owner'], c['due']) if x) or 'no owner'
            more = f'; and {len(acts) - 1} more' if len(acts) > 1 else ''
            lines.append(('Next', '; '.join(f"{_short(c['action'], 70)} ({who(c)})" for c in acts[:1]) + more))
        if ws.decision_text(area):
            moved = '; the model has changed since' if 'changed since' in ws.decision_text(area) else ''
            lines.append(('You decided', f"Go further ({a.decision['date']}){moved}"))
        out.append((area, status, cls, lines or [('Notes', 'Only notes so far; see the area brief')]))
    return out


def _cost_text(costs):
    known, low, high, qualitative = engine.cost_summary(costs)
    parts = [f'{_money(known)} known'] if known else []
    if high:
        parts.append(f'{_money(low)}–{_money(high)} estimated')
    if qualitative:
        parts.append(f'{len(qualitative)} not yet in dollars')
    return ', '.join(parts) or 'nothing with an amount yet'


def _summary_total(ws):
    worked = [a for a in AREAS if ws.worked_on(a)]
    costs = [c for a in worked for c in ws.own_rows('costs', a)]
    fig = ws.company_figures()
    known = [f'{label} {_money(fig[k])}' for label, k in (('sales', 'Sales'), ('costs', 'Costs'), ('operating profit', 'Profit'),
                                                          ('cash', 'Cash')) if fig[k] is not None]
    company = f"Company ({_company_source(ws)}): {', '.join(known)}. " if known else ''
    return worked, company + (f'Costs across these areas: {_cost_text(costs)}.' if costs else 'No costs entered yet.')


_SUMMARY_FOOT = ('Untouched example rows are left out; anything marked (example) is not your own figure. '
                 'This brief measures and compares; it does not decide.')


def build_summary(ws):
    worked, total = _summary_total(ws)
    L = ['3-MINUTE COMPANY BRIEF', 'Experience proposes. Reality tests. You decide.', RULE,
         f'{len(worked)} of {len(AREAS)} areas worked on. {total}']
    for area, status, _, lines in summary_facts(ws):
        L += ['', f'{area.upper()} - {status}'] + [f'  {label + ":":<15}{text}' for label, text in lines]
    rest = [a for a in AREAS if a not in worked]
    if rest:
        L += ['', f"Not worked on: {', '.join(rest)}"]
    return '\n'.join(L + ['', _SUMMARY_FOOT])


def build_summary_body(ws, date_text=''):
    worked, total = _summary_total(ws)
    H = ['<div class="bd"><header><div>',
         f'<p class="kind">Company brief{(" · " + _e(date_text)) if date_text else ""}</p>',
         '<h1>The business in 3 minutes</h1></div>',
         '<p class="motto">Experience proposes.<br>Reality tests. You decide.</p></header>',
         f'<p class="flag">{len(worked)} of {len(AREAS)} areas worked on. {_e(total)}</p>']
    for area, status, cls, lines in summary_facts(ws):
        H.append(f'<h2>{_e(area)} <span class="st {cls}">{_e(status)}</span></h2><dl>'
                 + ''.join(f'<dt>{_e(label)}</dt><dd>{_e(text)}</dd>' for label, text in lines) + '</dl>')
    rest = [a for a in AREAS if a not in worked]
    if rest:
        H.append(f"<p class='note'>Not worked on: {_e(', '.join(rest))}.</p>")
    H.append(f'<footer>{_e(_SUMMARY_FOOT)}</footer></div>')
    return '\n'.join(H)


def _page(title, body, font_css):
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_e(title)}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<style>{font_css}{_STYLE}{_PAGE}</style></head><body><div class="sheet">'
            f'{body}</div></body></html>')


def build_summary_html(ws, date_text='', font_css=''):
    return _page('Company brief', build_summary_body(ws, date_text), font_css)


def build_brief_html(ws, date_text='', font_css=''):
    """A complete, self-contained HTML page: open it in any browser and print or save as PDF."""
    return _page(f'Working brief – {ws.area}', build_brief_body(ws, date_text), font_css)


BRIEF_STYLE = _STYLE
