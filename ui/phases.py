"""One function per phase. Each reads the workspace and wires widgets to it; none holds data.

Every screen opens the same way: a sentence that states the situation in figures,
then the working tables, then the notes for the brief.
"""
import pandas as pd
import streamlit as st

from simulator.catalog import (
    AREAS, COST_KINDS, DIMENSIONS, FUNDING_MODES, OVERVIEW, PHASES, SIGNAL_PROMPTS, STATUSES,
)

from .brief_panel import open_brief, today
from .company import company_headline, render_check, render_company, render_cost_check, render_reality, sense_list
from .charts import gap_chart, option_chart, show
from .state import bind, keep_copy, key, pad_open, reset_area, table, value, with_origin, ws
from .scratchpad import render_scratchpad
from .style import dots, esc, gate_class, html_block, pill, usd

cc = st.column_config
NONE = 'None (compare all)'


def _w(full, beside_pad):
    """Column width: roomy normally, tighter while the scratch pad is open, so no column is cut off."""
    return beside_pad if pad_open() else full


def _plural(n, word, many=None):
    return f'{n} {word if n == 1 else (many or word + "s")}'


def _situation(markup, lede=None):
    html_block(f'<div class="situation">{markup}</div>' + (f'<p class="lede">{esc(lede)}</p>' if lede else ''))


def _section(title, lede=None):
    html_block(f'<p class="section">{esc(title)}</p>' + (f'<p class="lede">{esc(lede)}</p>' if lede else ''))


# ---------- 0. Overview ----------
BOARD = [2.2, 1.5, 2.6, 1.8, 0.9, 0.9]


def overview():
    w = ws()
    rows = w.overview()
    own = [r for r in rows if r['Own']]
    blocked = [r for r in own if r['Conditions'].startswith('Blocked')]
    if not own:
        lead = f'All {len(rows)} areas show a starting example. Nothing here is yours yet.'
    else:
        how_many = '' if len(own) == 1 else f'{len(blocked)} of them '
        state = (f'<span class="red">{how_many}blocked</span> by a critical condition' if blocked
                 else 'with no critical condition open')
        lead = f'You are working on <strong>{_plural(len(own), "area")}</strong>, {state}.'
        if len(own) < len(rows):
            lead += f' The other {len(rows) - len(own)} still show the starting example.'
    _situation(lead, 'Start with an idea in the scratch pad, or open the area you care about and ignore the rest. '
                     'Each area keeps its own figures.')
    with st.expander('Scratch pad: test an idea', icon=':material/edit_note:',
                     expanded=st.session_state.get('parsed') is not None):
        render_scratchpad(title=False)
    with st.expander('Company numbers: compare your ideas with them', icon=':material/database:'):
        render_company()
    if w.has_company():
        html_block(f'<p class="lede">Company numbers in use: {esc(company_headline())}.</p>')

    html_block('<div class="board-head" style="grid-template-columns:'
               + ' '.join(f'{x}fr' for x in BOARD) + '">'
               '<span>Area</span><span>Behind plan</span><span>Widest adverse gap</span>'
               '<span>Conditions</span><span>Actions set</span><span></span></div>')
    for r in rows:
        name = r['Area']
        signals = [m['signal'] for m in w.metric_rows(name)]
        headline, _, blockers = w.condition_status(name)
        gate = (pill(f'Blocked by {len(blockers)} critical', 'blocked') if blockers
                else pill(headline, gate_class(headline)))
        focus = r['Focus option']
        c = st.container(key=key('boardrow', name)).columns(BOARD, vertical_alignment='center', gap='small')
        c[0].markdown(f'<div class="area-name" title="{esc(AREAS[name]["question"])}" >{esc(name)}'
                      + ('' if r['Own'] else ' <span class="tag">Example</span>') + '</div>',
                      unsafe_allow_html=True)
        c[1].markdown(f'<div class="cell nowrap">{dots(signals)}{esc(r["Adverse signals"]) if signals else "No measures"}</div>',
                      unsafe_allow_html=True)
        c[2].markdown(f'<div class="cell">{esc(r["Largest adverse gap"])}'
                      + (f'<br><small>Focus: {esc(focus)}</small>' if focus != '-' else '') + '</div>',
                      unsafe_allow_html=True)
        c[3].markdown(gate, unsafe_allow_html=True)
        c[4].markdown(f'<div class="cell">{r["Open actions"]} of {len(w.open_conditions(name))}</div>',
                      unsafe_allow_html=True)
        c[5].button('Open', key=key('open', name), width='stretch',
                    help=f'Work on {name}', on_click=lambda a=name: ws().open_area(a))


# ---------- 1. Diagnose ----------
def _frame():
    w = ws()
    a = w.work
    # Decided once per visit: otherwise it would fold shut while the next box is being typed in.
    opened = st.session_state.setdefault(key('frame_open', w.area), not (a.problem or a.objective))
    with st.expander('The question: problem, result wanted, your thesis, concerns',
                     expanded=opened, icon=':material/edit_note:'):
        c1, c2 = st.columns(2)
        for col, label, field in ((c1, 'Problem or change', 'problem'), (c1, 'Result you want', 'objective'),
                                  (c2, 'Your thesis (proposed approach)', 'approach')):
            k = key('frame', field, w.area)
            col.text_area(label, key=bind(k, getattr(a, field)), height=80,
                          on_change=lambda f=field, kk=k: ws().set_frame(**{f: value(kk)}))
        k = key('frame', 'concerns', w.area)
        c2.text_area('Concerns (one per line)', key=bind(k, '\n'.join(a.concerns)), height=80,
                     on_change=lambda kk=k: ws().set_frame(concerns=value(kk)))


def diagnose():
    w = ws()
    rows = w.metric_rows()
    adverse = [r for r in rows if r['signal'] == 'Adverse']
    worst = max(adverse, key=lambda r: abs(r['variance_pct'] or 0), default=None)
    if not rows:
        _situation('No measures yet. Add the figures you track in the table below.')
    elif worst:
        pct = (f", {abs(worst['variance_pct']):.1f}% worse than plan" if worst['variance_pct'] is not None
               else '')
        _situation(f'<strong>{len(adverse)} of {len(rows)}</strong> measures are behind plan. '
                   f'The widest gap is {esc(worst["name"])}{pct}.')
    else:
        _situation(f'All {len(rows)} measures are on or ahead of plan.')
    _frame()

    _section('Plan against actual', 'Edit any figure, or add your own measures in the empty last row.')
    table('metrics',
          with_origin('metrics', w.work.metrics, [{'Measure': r['name'], 'Plan': r['expected'], 'Actual': r['actual'],
            'Higher is better': r['higher_is_better'], 'Gap': r['variance'],
            'Gap (%)': r['variance_pct'], 'Signal': r['signal']} for r in rows]),
          {'Measure': 'name', 'Plan': 'expected', 'Actual': 'actual', 'Higher is better': 'higher_is_better'},
          ids=[r['id'] for r in rows], extra=['Gap', 'Gap (%)', 'Signal'],
          disabled=['Gap', 'Gap (%)', 'Signal'],
          column_config={'Measure': cc.TextColumn(width=_w(196, 150)),
                         'Plan': cc.NumberColumn(width=_w(90, 64)),
                         'Actual': cc.NumberColumn(width=_w(90, 72)),
                         'Higher is better': cc.CheckboxColumn('Higher better', width=_w(130, 98)),
                         'Gap': cc.NumberColumn(format='%+g', width=_w(80, 56)),
                         'Gap (%)': cc.NumberColumn(format='%+.1f%%', width=_w(90, 68)),
                         'Signal': cc.TextColumn(width=_w(100, 74))})

    if rows:
        _section('Where the gaps are')
        left, right = st.columns([1.7, 1], gap='large')
        show(gap_chart(rows), left)
        with right:
            focus = st.selectbox('Question a measure', [r['name'] for r in rows], key=key('probe', w.area))
            sig = next(r['signal'] for r in rows if r['name'] == focus)
            st.info(SIGNAL_PROMPTS[sig], icon=':material/help:')


# ---------- 2. Explore ----------
def _focus_selector(col):
    w = ws()
    names = {0: NONE, **{o['id']: o['name'] for o in w.work.options}}  # 0 = no focus (ids start at 1)
    k = key('focus', w.area)
    col.selectbox('Focus option (optional)', list(names), format_func=names.get,
                  key=bind(k, w.work.selected_option or 0),
                  on_change=lambda: ws().select_option(value(k) or None))


def explore():
    w = ws()
    a = w.work
    rows = w.option_rows()
    if rows:
        _situation(f'<strong>{_plural(len(rows), "option")}</strong> under test, with benefits at '
                   f'{a.benefit_factor:.0%} of plan and the downside at {a.downside_factor:.0%} of its estimate.',
                   'The figures below are facts under that stress test, not a ranking.')
    else:
        _situation('No options yet. Add the moves worth testing in the table below.')

    _section('Options', 'Figures in $k. Edit, add your own in the empty last row, or delete rows. '
                        'Benefit means extra profit or savings, not extra sales. '
                        'Funding is a label for discussion; it does not change the figures.')
    table('options',
          with_origin('options', a.options, [{'Option': o['name'], 'Funding': o['funding'], 'Investment ($k)': o['investment'],
            'Benefit ($k)': o['benefit'], 'Downside ($k)': o['downside'], 'Months': o['months']}
           for o in a.options]),
          {'Option': 'name', 'Funding': 'funding', 'Investment ($k)': 'investment',
           'Benefit ($k)': 'benefit', 'Downside ($k)': 'downside', 'Months': 'months'},
          ids=[o['id'] for o in a.options],
          column_config={'Option': cc.TextColumn(width=_w(190, 140)),
                         'Funding': cc.SelectboxColumn(options=FUNDING_MODES, width=_w(200, 120)),
                         'Investment ($k)': cc.NumberColumn('Invest', width=_w(95, 76), min_value=0),
                         'Benefit ($k)': cc.NumberColumn('Benefit', width=_w(95, 80), min_value=0,
                                                         help='Extra profit or savings, not extra sales'),
                         'Downside ($k)': cc.NumberColumn('Downside', width=_w(105, 90), min_value=0),
                         'Months': cc.NumberColumn(width=_w(95, 78), min_value=0, step=1)})

    _section('Stress test', 'What if benefits come in lower, or the downside hits harder?')
    s0, s1, s2 = st.columns([1.1, 1, 1], gap='large')
    _focus_selector(s0)
    s1.slider('Benefit realised (%)', 0, 150, step=5, key=bind(key('sb', w.area), round(a.benefit_factor * 100)),
              on_change=lambda: ws().set_stress(benefit=value(key('sb', ws().area)) / 100))
    s2.slider('Downside severity (%)', 0, 200, step=10, key=bind(key('sd', w.area), round(a.downside_factor * 100)),
              on_change=lambda: ws().set_stress(downside=value(key('sd', ws().area)) / 100))

    if rows:
        _section('Net result against downside, after the stress test')
        show(option_chart(rows, a.selected_option))
        df = pd.DataFrame(rows).drop(columns=['id', 'Funding']).rename(columns={'Break-even (%)': 'Pays back at'})
        figures = [c for c in df.columns if c.endswith('($k)')]
        st.dataframe(df.style.format(usd, subset=figures), hide_index=True, width='stretch',
                     column_config={**{c: cc.NumberColumn(c.replace(' ($k)', '')) for c in figures},
                                    'Pays back at': cc.NumberColumn(format='%.0f%%', help='Share of the planned '
                                                                    'benefit needed to cover the investment')})
        render_check(rows)


# ---------- 3. Reality Check ----------
def _gate():
    headline, detail, blockers = ws().condition_status()
    if blockers:
        items = ''.join(f'<li>{esc(c["statement"])} <small>({esc(c["status"].lower())})</small></li>'
                        for c in blockers)
        html_block(f'<div class="gate blocked"><b>Critical and still open</b>'
                   f'<ul>{items}</ul></div>')
    elif headline == 'Open items':
        html_block(f'<div class="gate open"><p>{esc(detail)}</p></div>')
    elif headline.startswith('All'):
        html_block(f'<div class="gate clear"><p><b>{esc(headline)}.</b> This describes the conditions you '
                   'stated; the decision stays yours.</p></div>')
    else:
        html_block(f'<div class="gate"><p>{esc(detail)}</p></div>')


def reality_check():
    w = ws()
    conds = w.work.conditions
    supported = sum(1 for c in conds if c['status'] == 'Supported')
    if conds:
        _situation(f'<strong>{supported} of {len(conds)}</strong> conditions are supported.',
                   'Internal, external (suppliers, market, banks) and stakeholder (clients, staff) conditions. '
                   'Mark as Critical anything that sinks the plan if it fails.')
    else:
        _situation('No conditions yet. Write down what must be true for the plan to work.')
    render_reality()
    _gate()
    table('conditions',
          with_origin('conditions', conds, [{'Type': c['dimension'], 'What must be true': c['statement'], 'Status': c['status'],
            'Critical': c['critical']} for c in conds]),
          {'Type': 'dimension', 'What must be true': 'statement', 'Status': 'status', 'Critical': 'critical'},
          ids=[c['id'] for c in conds],
          column_config={'Type': cc.SelectboxColumn(options=DIMENSIONS, width=_w(120, 96)),
                         'What must be true': cc.TextColumn(width=_w(445, 310)),
                         'Status': cc.SelectboxColumn(options=STATUSES, width=_w(120, 100)),
                         'Critical': cc.CheckboxColumn(width=_w(100, 80))})


# ---------- 4. Costs ----------
def _exposure(known, low, high, qual):
    total = max(known + high, 1e-9)
    k, lo, hi = 100 * known / total, 100 * low / total, 100 * (high - low) / total
    html_block(
        '<div class="exposure"><div class="figs">'
        f'<div><small>Known (committed or quoted)</small><div class="n">{usd(known)}</div></div>'
        f'<div><small>Estimated range</small><div class="n">{usd(low)}–{usd(high)}</div></div>'
        f'<div><small>Not yet in dollars</small><div class="n">{len(qual)}</div></div></div>'
        f'<div class="bar"><span class="k" style="left:0;width:{k:.2f}%"></span>'
        f'<span class="lo" style="left:{k:.2f}%;width:{lo:.2f}%"></span>'
        f'<span class="hi" style="left:{k + lo:.2f}%;width:{hi:.2f}%"></span></div>'
        '<div class="legend"><span><i style="background:#1B2A4A"></i>Known</span>'
        '<span><i style="background:#6F7E99"></i>Estimated, low end</span>'
        '<span><i style="background:#C3CBD8"></i>Up to the high end</span>'
        f'<span>Worst case {usd(known + high)}</span></div></div>')


def costs():
    w = ws()
    known, low, high, qual = w.cost_summary()
    q = f', and {_plural(len(qual), "cost")} not yet in dollars' if qual else ''
    _situation(f'<strong>{usd(known)}</strong> is committed. Another {usd(low)} to {usd(high)} is estimated{q}.')
    _exposure(known, low, high, qual)
    if qual:
        html_block(f'<p class="lede" style="margin-top:.6rem">Not yet in dollars: {esc(", ".join(qual))}</p>')
    focus = w.selected_row()
    if focus:
        html_block(f'<p class="lede">For comparison, the focus option <b>{esc(focus["Option"])}</b> assumes an '
                   f'investment of {usd(focus["Investment ($k)"])}.</p>')

    _section('Cost items', 'Known = committed or quoted. Estimated = a low–high range. '
                           'Qualitative = real but not in dollars yet. Figures in $k.')
    items = w.work.costs
    table('costs',
          with_origin('costs', items, [{'Item': c['name'], 'Certainty': c['kind'], 'Low / amount ($k)': c['low'], 'High ($k)': c['high']}
           for c in items]),
          {'Item': 'name', 'Certainty': 'kind', 'Low / amount ($k)': 'low', 'High ($k)': 'high'},
          ids=[c['id'] for c in items],
          column_config={'Item': cc.TextColumn(width=_w(365, 230)),
                         'Certainty': cc.SelectboxColumn(options=COST_KINDS, width=_w(140, 108)),
                         'Low / amount ($k)': cc.NumberColumn('Low or amount', width=_w(150, 132), min_value=0),
                         'High ($k)': cc.NumberColumn('High', width=_w(130, 90), min_value=0)})
    render_cost_check()


# ---------- 5. Act ----------
def act():
    w = ws()
    open_c = w.open_conditions()
    owned = sum(1 for c in open_c if c['owner'] and c['action'])
    if not open_c:
        _situation('Nothing is open. Every condition is marked Supported.')
        _gate()
        return
    _situation(f'<strong>{_plural(len(open_c), "open condition")}</strong>, {owned} with an action and an owner.',
               'One concrete move per open condition: the action, an owner, a date. '
               'Set Status to Supported when it is resolved.')
    _gate()
    table('conditions',
          [{'Condition': ('⚑ ' if c['critical'] else '') + c['statement'], 'Status': c['status'],
            'Action': c['action'], 'Owner': c['owner'], 'Due': c['due']} for c in open_c],
          {'Status': 'status', 'Action': 'action', 'Owner': 'owner', 'Due': 'due'},
          ids=[c['id'] for c in open_c], name='actions', dynamic=False, disabled=['Condition'],
          column_config={'Condition': cc.TextColumn(width=_w(380, 200)),
                         'Status': cc.SelectboxColumn(options=STATUSES, width=_w(110, 98)),
                         'Action': cc.TextColumn(width=_w(230, 150)),
                         'Owner': cc.TextColumn(width=_w(100, 80)), 'Due': cc.TextColumn(width=_w(90, 70))})
    html_block('<p class="lede" style="margin-top:.4rem">⚑ marks a critical condition.</p>')


def _go_further():
    ws().go_further(today())


def _decision():
    """The end of the road for an idea: what the model leaves open, then the executive's own call."""
    w = ws()
    _section('Your decision', 'The app measures and lists what is open. Going further or resetting is up to you.')
    points = w.open_points()
    if points:
        html_block('<div class="gate"><b>The model does not cover yet</b><ul>'
                   + ''.join(f'<li>{esc(text)} <small>({esc(phase[3:])})</small></li>' for phase, text in points)
                   + '</ul></div>')
    sense = w.sense()
    if sense:
        html_block(f'<div class="gate"><b>Against the company numbers</b>{sense_list(sense)}</div>')
    said = w.decision_text()
    if said:
        html_block(f'<div class="gate clear"><p>{esc(said)}</p></div>')
    c1, c2, _ = st.columns([1, 1, 1])
    if said and 'changed since' not in said:
        c1.button('Withdraw the decision', width='stretch', on_click=lambda: ws().withdraw_decision())
    else:
        c1.button('Go further', width='stretch', icon=':material/check:', on_click=_go_further,
                  help='Records your decision and the date, and shows it in the brief')
    with c2.popover('Reset the idea…', width='stretch', icon=':material/restart_alt:'):
        st.write(f'{w.area} goes back to the starting example. Your scratch pad notes stay, so you can rework them.')
        st.button('Yes, reset it', key='reset_idea', width='stretch', on_click=reset_area)


def _clear_examples():
    go, kept = keep_copy('clearing')
    if go:
        ws().clear_examples()
        st.session_state.flash = f'Example rows removed.{kept}'


def _example_notice():
    n, total = ws().example_count()
    if not n:
        return
    c0, c1, c2 = st.columns([2.2, 1, 1], vertical_alignment='center')
    c0.markdown(f'<p class="lede" style="margin:0">{n} of {total} rows in this area are still the starting '
                'example, not your figures.</p>', unsafe_allow_html=True)
    c1.button('Remove them', key='ex_clear', width='stretch', on_click=_clear_examples,
              help='Your own rows stay')
    c2.button('They are right for me', key='ex_keep', width='stretch', on_click=lambda: ws().confirm_examples(),
              help='Counts them as your own figures from now on')


PHASE_VIEWS = dict(zip(PHASES, (overview, diagnose, explore, reality_check, costs, act)))


# ---------- notes + navigation under every phase ----------
def render_phase():
    w = ws()
    if w.phase != OVERVIEW:
        _example_notice()
    PHASE_VIEWS[w.phase]()
    if w.phase == PHASES[-1]:
        _decision()
    if w.phase != OVERVIEW:
        _section(f'Your notes for {w.phase[3:]}')
        k = key('note', w.area, w.phase)
        st.text_area(f'Your notes for {w.phase}', height=90, key=bind(k, w.note()),
                     on_change=lambda: ws().set_note(value(k)), label_visibility='collapsed',
                     placeholder='Key takeaways for the brief…')
    st.write('')
    ix = PHASES.index(w.phase)
    b1, _, b3 = st.columns([1, 1.3, 1])
    if ix > 0:
        b1.button('Previous', icon=':material/arrow_back:', width='stretch', on_click=lambda: ws().step_phase(-1))
    if ix < len(PHASES) - 1:
        b3.button('Next', icon=':material/arrow_forward:', type='primary', width='stretch',
                  on_click=lambda: ws().step_phase(1))
    elif b3.button('Open the brief', icon=':material/description:', type='primary', width='stretch',
                   key='brief_footer'):  # the last step ends in the brief
        open_brief()
