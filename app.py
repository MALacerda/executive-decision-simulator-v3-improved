"""Executive Decision Simulator 3.0 - entry point.   Run:  streamlit run app.py --server.address localhost

This file only lays out the page. Business areas and starting figures live in
simulator/catalog.py, calculations in simulator/engine.py, the executive's work
in simulator/workspace.py, autosave in simulator/storage.py, screens in ui/.
"""
import streamlit as st

from simulator import storage
from simulator.catalog import OVERVIEW
from ui.header import render_context_strip, render_phase_nav
from ui.phases import render_phase
from ui.scratchpad import render_scratchpad
from ui.sidebar import render_sidebar
from ui.state import local_mode, pad_open, ws
from ui.style import inject

st.set_page_config(page_title='Executive Decision Simulator', page_icon=':material/balance:', layout='wide')

# Every change arrives through a callback that runs before this script, so saving here
# captures it at once - nothing is lost if the laptop closes or the power goes.
# Online (hosted) there is no autosave: visitors must never share one file on the server.
st.session_state.local = local_mode()
st.session_state.saved_at = storage.save(ws()) if st.session_state.local else None

inject()
render_sidebar()
render_context_strip()
render_phase_nav()
if st.session_state.get('flash'):
    st.toast(st.session_state.pop('flash'))

if ws().phase == OVERVIEW:  # the board gets the full width; its scratch pad sits above the board
    render_phase()
else:
    if pad_open():
        main_col, side_col = st.columns([2.6, 1], gap='large')
        with main_col:
            render_phase()
        with side_col:
            render_scratchpad()
    else:  # closed: the tables get the full width
        render_phase()
