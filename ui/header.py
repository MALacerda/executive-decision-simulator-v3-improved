import streamlit as st

from simulator.catalog import AREAS, OVERVIEW, PHASES

from .state import bind, pad_open, value, ws
from .style import esc, gate_class, html_block, usd


def render_context_strip():
    """The presentation box on the Overview; a masthead and the ledger band on working screens."""
    w = ws()
    if w.phase == OVERVIEW:
        html_block('<div class="hero"><div class="hero-eyebrow">Executive Decision Simulator</div>'
                   '<h1>See the whole business.<br>Pressure-test the decision before you commit.</h1>'
                   '<p class="hero-sub">Experience proposes. Reality tests. You decide. Walk through each business '
                   'area below, surface what is blocked, and stress-test assumptions before taking action.</p></div>')
        return
    headline, _, blockers = w.condition_status()
    focus = w.selected_row()
    known, low, high, qual = w.cost_summary()
    a = w.work
    if blockers:
        cond = f'Blocked by {len(blockers)} critical condition' + ('s' if len(blockers) > 1 else '')
    else:
        cond = headline
    cost = f'{usd(known)} known, {usd(low)}–{usd(high)} estimated'
    stress = f'{a.benefit_factor:.0%} and {a.downside_factor:.0%}'
    html_block(
        f'<div class="mast"><div><h1>{esc(w.area)}</h1><p>{esc(AREAS[w.area]["question"])}</p></div></div>'
        f'<div class="ledger">'
        f'<div><small>Focus option</small><b>{esc(focus["Option"]) if focus else "Comparing all"}</b></div>'
        f'<div class="is-{gate_class(headline)}"><small>Conditions</small><b>{esc(cond)}</b></div>'
        f'<div><small>Cost exposure</small><b>{cost}</b></div>'
        f'<div><small>Stress test: benefit, downside</small><b>{stress}</b></div>'
        f'</div>')


def _on_nav():
    if value('nav'):  # clicking the active phase again deselects it; ignore that
        ws().go_to_phase(value('nav'))


def _toggle_pad():
    st.session_state.pad_open = not pad_open()


def render_phase_nav():
    row = st.container(key='navrow')
    if ws().phase == OVERVIEW:  # the overview has its own pad above the board, so the steps get the full width
        nav, pad = row, None
    else:
        nav, pad = row.columns([4.2, 1], vertical_alignment='center')
    nav.segmented_control('Phase', PHASES, key=bind('nav', ws().phase), on_change=_on_nav,
                          label_visibility='collapsed')
    if pad is not None:
        pad.button('Close scratch pad' if pad_open() else 'Scratch pad', key='pad_toggle', width='stretch',
                   icon=':material/edit_note:', on_click=_toggle_pad)
