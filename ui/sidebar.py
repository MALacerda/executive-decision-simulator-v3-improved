import streamlit as st

from simulator import Workspace
from simulator.catalog import AREAS, OVERVIEW

from .brief_panel import open_brief, open_summary
from .state import bind, keep_copy, replace_workspace, reset_area, value, ws
from .style import esc, html_block


def _import_file():
    uploaded = value('upload')
    if uploaded is None:
        return
    try:
        text = uploaded.getvalue().decode('utf-8')
        Workspace.from_json(text)  # check the whole file before touching the current work
    except Exception as e:  # keep the current work and say why
        st.session_state.flash = f'Could not load that file: {e}'
        return
    go, kept = keep_copy('import')
    if go:
        replace_workspace(Workspace.from_json(text, into=ws()))
        st.session_state.flash = f'File loaded.{kept}'


def _start_fresh():
    go, kept = keep_copy('reset')
    if go:
        replace_workspace(Workspace())
        st.session_state.flash = f'Started fresh.{kept}'


def render_sidebar():
    w = ws()
    with st.sidebar:
        html_block('<p class="brand">Executive Decision Simulator</p>'
                   '<p class="motto">Experience proposes. Reality tests. You decide.</p>')

        st.selectbox('Business area', list(AREAS), key=bind('area', w.area),
                     on_change=lambda: ws().set_area(value('area')))
        if w.phase != OVERVIEW:  # the overview is about the whole business, not one area
            html_block(f'<p class="side-q">{esc(AREAS[w.area]["question"])}</p>')
        if w.phase == OVERVIEW:
            if st.button('Open the company brief', width='stretch', icon=':material/description:',
                         help='The areas you worked on, in one 3-minute summary'):
                open_summary()
        elif st.button('Open the brief', width='stretch', icon=':material/description:'):
            open_brief()

        st.divider()
        local = st.session_state.get('local', True)
        saved_at = st.session_state.get('saved_at')
        if not local:
            html_block('<p class="saved warn"><i></i>Online demo: work is kept only while this tab is open. '
                       'Use Export to keep a copy.</p>')
        elif saved_at:
            html_block(f'<p class="saved"><i></i>Saved at {saved_at:%H:%M}</p>')
        else:
            html_block('<p class="saved warn"><i></i>Not saved yet. Use Export to keep a copy.</p>')

        st.download_button('Export workspace (.json)', w.to_json(), file_name='decision_workspace.json',
                           mime='application/json', width='stretch', icon=':material/download:')
        st.file_uploader('Import a workspace (.json)', type=['json'], key='upload')
        if value('upload') is not None:
            st.button('Load this file', width='stretch', on_click=_import_file,
                      help='A workspace file replaces the current work. A single-case file is added to the open area.')

        with st.popover('Reset…', width='stretch', icon=':material/restart_alt:'):
            st.button(f'Reset {w.area} to the starting example', width='stretch',
                      on_click=reset_area)
            st.button('Start fresh: all areas', width='stretch', on_click=_start_fresh)

        if local:
            st.caption('Runs on this computer only. Your work is not sent online.')
        else:
            st.caption('Online demo. Use the example figures, not real company data.')
