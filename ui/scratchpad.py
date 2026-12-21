"""Scratch pad: think freely; nothing enters the model until you choose to add it."""
import streamlit as st

from simulator.catalog import AREAS, EXAMPLE_NOTES, PHASES
from simulator.engine import break_even, option_rows, parse_notes

from .state import bind, money, value, ws
from .style import html_block

HELP = """Lines the reader understands (anything else stays here untouched). Money in $k.
Write 1200, not 1,200 or 1.200: a dot or comma is read as a decimal.

```
Idea: Faster delivery for client A, cost 30, benefit 75, downside 40, 1 month
Must be true (critical): Client A pays for it
Problem: …        Objective: …        Approach: …
Concerns: first; second
Metric: Scrap rate (%) | 2.0 | 3.1 | lower
Option: Dual sourcing | 60 | 130 | 65 | 8
Condition [External] (Critical): Supplier accepts penalties
Cost: Engineering hours | known | 20
Cost: Tooling | estimated | 40-60
Cost: Customer credibility | qualitative
```
Benefit means extra profit or savings, not extra sales.
Conditions can also carry (Supported) or (Challenged); the default is Unresolved."""


def _read():
    st.session_state.parsed = parse_notes(ws().scratch)


def _apply():
    parsed = st.session_state.pop('parsed')
    n = ws().apply_notes(parsed, drop_examples=bool(value('drop_examples')))
    if parsed['options']:  # the idea has figures: look deeper at once
        ws().go_to_phase(PHASES[2])
    st.session_state.flash = f'Model built in {ws().area}: {n} new item(s).'


def _example():
    current = ws().scratch.rstrip()  # never overwrite the executive's own notes
    ws().set_scratch(f'{current}\n\n{EXAMPLE_NOTES}' if current else EXAMPLE_NOTES)
    st.session_state.pop('parsed', None)


def _option_line(o):
    """The first test of an idea's numbers, before it enters the model."""
    net = option_rows([{'id': 0, **o}])[0]['Net upside ($k)']
    even = break_even(o)
    pays = ('never pays back: no benefit' if even is None else 'does not pay back even in full' if even > 100
            else f'pays back if {even:.0f}% of the benefit arrives')
    return (f"{o['name']}: {money(o['investment'])} in, {money(o['benefit'])} benefit (extra profit or savings), net {money(net)}, "
            f"downside {money(o['downside'])}, {o['months']} month{'' if o['months'] == 1 else 's'}; {pays}")


def _preview(p):
    lines = []
    for label, field in (('Problem', 'problem'), ('Objective', 'objective'), ('Thesis', 'approach')):
        if p[field]:
            now = getattr(ws().work, {'Problem': 'problem', 'Objective': 'objective', 'Thesis': 'approach'}[label])
            lines.append(f'- **{label}:** {p[field]}' + (f' *(replaces: {now})*' if now and now != p[field] else ''))
    lines += [f'- **Concern:** {c}' for c in p['concerns']]
    lines += [f"- **Measure:** {m['name']} (plan {m['expected']:g}, actual {m['actual']:g})" for m in p['metrics']]
    lines += [f'- **Option:** {_option_line(o)}' for o in p['options']]
    if ws().has_company():
        for o in p['options']:
            facts = ws().sense_for(option_rows([{'id': 0, **o}])[0])
            lines += [f'- **{o["name"]}, against your numbers:** ' + ' '.join(t for t, _ in facts).replace('$', '\\$')]
    lines += [f"- **Condition:** {c['statement']}{' (critical)' if c['critical'] else ''}" for c in p['conditions']]
    lines += [f"- **Cost:** {c['name']} ({c['kind'].lower()})" for c in p['costs']]
    return lines


def render_scratchpad(title=True):
    w = ws()
    html_block(('<p class="pad-title">Scratch pad</p>' if title else '') +
               '<p class="pad-sub">Write an idea and its numbers. The app builds a model from it, for you to look at '
               'deeper, check against reality, then go further or reset. Nothing is built until you confirm. '
               'Benefit means extra profit or savings, not extra sales.</p>')
    st.text_area('Scratch pad', height=260, label_visibility='collapsed', key=bind('scratch', w.scratch),
                 on_change=lambda: ws().set_scratch(value('scratch')),
                 placeholder='Idea: Faster delivery for client A, cost 30, benefit 75, downside 40, 1 month\n'
                             'Must be true (critical): Client A pays for it\nOr just think out loud. Money in $k.')
    st.button('Build a model from my notes…', width='stretch', on_click=_read, icon=':material/input:',
              help='Preview what can be added to the open area. Nothing is added until you confirm.')
    c1, c2 = st.columns(2)
    c1.button('Load example', width='stretch', on_click=_example)
    c2.download_button('Export .txt', w.scratch or ' ', file_name='scratchpad.txt', mime='text/plain',
                       width='stretch', icon=':material/download:')

    parsed = st.session_state.get('parsed')
    if parsed is not None:
        with st.container(border=True):
            found = _preview(parsed)
            if found:
                if w.phase == PHASES[0]:  # no area is open on the overview, so ask where the idea belongs
                    st.selectbox('Which area does it belong to?', list(AREAS), key=bind('pad_area', w.area),
                                 on_change=lambda: ws().set_area(value('pad_area')))
                st.markdown(f'**The model for {w.area}:**\n' + '\n'.join(found))
                if w.example_count()[0]:
                    st.checkbox('Remove the example rows first, so the idea stands on its own', value=True,
                                key='drop_examples', help='Your own rows always stay')
                st.button('Build the model', type='primary', width='stretch', on_click=_apply)
                st.button('Discard', width='stretch', on_click=lambda: st.session_state.pop('parsed', None))
            else:
                st.markdown('Nothing in the notes matches the formats below yet.')
                st.button('Close', on_click=lambda: st.session_state.pop('parsed', None))
            if parsed['unclear']:
                st.warning('**Not added, please check:**\n'
                           + '\n'.join(f"- `{line.replace('`', ' ')}`" + (f" {parsed['needs'][line]}" if line in parsed['needs'] else '') for line in parsed['unclear'])
                           + '\n\nWrite figures in \\$k without thousands separators: 1200, not 1,200 or 1.200.')
            free = len(parsed['unread']) - len(parsed['unclear'])
            if free:
                st.caption(f'{free} line(s) left as free notes.')
    with st.expander('Note formats the reader understands'):
        st.markdown(HELP)
