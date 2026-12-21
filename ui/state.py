"""How the screens talk to the workspace.

One rule keeps everything in sync: the Workspace is the single source of truth.
Before a widget is drawn its value is copied from the workspace (`bind`); when
the executive changes it, a callback writes it back through a workspace method.
"""
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from simulator import Workspace, storage


_LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1', '[::1]'}


def local_mode() -> bool:
    """True when the app runs on the executive's own computer, so autosave to disk is safe.

    When hosted online (e.g. Streamlit Community Cloud) every visitor would share one
    autosave file on the server, so there work stays in the browser session only.
    DECISION_SIM_AUTOSAVE=1 or 0 overrides the automatic choice.
    """
    forced = os.environ.get('DECISION_SIM_AUTOSAVE', '').strip()
    if forced in ('0', '1'):
        return forced == '1'
    if str(Path(__file__).resolve()).startswith('/mount/src/'):  # Streamlit Community Cloud
        return False
    try:
        host = (st.context.headers.get('Host') or '').strip().lower()
    except Exception:
        host = ''
    if not host:  # no browser request (headless tests): treat as this computer
        return True
    name = host.rsplit(':', 1)[0] if not host.startswith('[') else host.split(']')[0] + ']'
    return name in _LOCAL_HOSTS


def ws() -> Workspace:
    if 'ws' not in st.session_state:
        loaded, message = storage.load() if local_mode() else (None, None)
        st.session_state.ws = loaded or Workspace()
        if message:
            st.session_state.flash = message
    return st.session_state.ws


def replace_workspace(new):
    """Swap in a new workspace (reset or load) and forget every widget value."""
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.session_state.ws = new


def keep_copy(reason):
    """(may continue, sentence for the message). Work is only replaced once its copy is safely on disk."""
    if not st.session_state.get('local', True):
        return True, ''  # online demo: nothing is ever written to the shared server
    try:
        name = storage.keep_copy(ws(), reason)
    except OSError:
        st.session_state.flash = ('Nothing was changed: a safety copy of your work could not be saved. '
                                  'Use Export workspace first.')
        return False, ''
    return True, f' The previous work was kept as {name}.' if name else ''


def reset_area():
    go, kept = keep_copy('reset')
    if go:
        ws().reset_area()
        st.session_state.flash = f'{ws().area} is back to the starting example.{kept}'


def bind(k, value):
    """Show the workspace value in the widget with key k. Call right before drawing it.

    Written only when it differs: writing it on every refresh would wipe what is being typed at that moment.
    """
    if k not in st.session_state or st.session_state[k] != value:
        st.session_state[k] = value
    return k


def key(*parts):
    return '|'.join(str(p) for p in parts)


def value(k):
    return st.session_state.get(k)


def pad_open() -> bool:
    """The scratch pad starts closed on the working screens, so every table column is in view."""
    return st.session_state.get('pad_open', False)


def money(x):
    """$ amount safe for Markdown (a pair of $ would otherwise render as maths)."""
    if x is None:
        return '-'
    sign, x = '-' if x < 0 else '', abs(x)
    return f'{sign}\\${x:,.0f}k' if float(x).is_integer() else f'{sign}\\${x:,.1f}k'


# ---------- editable tables ----------
EXAMPLE = 'Example'


def with_origin(kind, source, shown):
    """Add an Origin column that marks starting-example rows. Left out when there are none, or beside the pad."""
    if pad_open() or not any(ws().is_example(kind, r) for r in source):
        return shown
    return [{**d, 'Origin': EXAMPLE if ws().is_example(kind, r) else 'Yours'} for r, d in zip(source, shown)]


def _missing(v):
    try:
        return v is None or v != v  # None or NaN; an emptied text cell ('') is a real edit
    except Exception:
        return False


def _apply_table(editor_key, kind, ids, columns, rev_key):
    state = st.session_state.get(editor_key) or {}

    def to_fields(row):
        return {columns[c]: v for c, v in row.items() if c in columns and not _missing(v)}

    edited = {p: to_fields(ch) for p, ch in state.get('edited_rows', {}).items()}
    added = [to_fields(r) for r in state.get('added_rows', [])]
    deleted = state.get('deleted_rows', [])
    added_ok, deleted_ok = ws().apply_table_edits(kind, ids, edited=edited, added=added, deleted=deleted)
    # Redraw the table fresh after any real change, so a row edit can never land on the wrong row.
    # A new row that has no name yet stays pending in the table until it gets one.
    if edited or added_ok or deleted_ok:
        st.session_state[rev_key] = st.session_state.get(rev_key, 0) + 1


def table(kind, rows, columns, *, ids, name=None, extra=None, column_config=None, disabled=(), dynamic=True,
          height=None):
    """Editable table bound to one kind of workspace rows.

    rows: list of dicts with display columns; columns: display column -> workspace field.
    name: unique table name when two screens edit the same rows (it keeps their edits apart).
    """
    area, name = ws().area, name or kind
    rev_key = key('rev', name, area)
    editor_key = key('table', name, area, st.session_state.get(rev_key, 0))
    df = pd.DataFrame(rows, columns=list(rows[0].keys()) if rows else list(columns) + list(extra or []))
    kwargs = dict(height=height) if height else {}
    st.data_editor(
        df, key=editor_key, hide_index=True, width='stretch',
        num_rows='dynamic' if dynamic else 'fixed',
        column_config={'Origin': st.column_config.TextColumn(width=78), **(column_config or {})},
        disabled=[*disabled, 'Origin'],
        on_change=_apply_table, args=(editor_key, kind, list(ids), columns, rev_key), **kwargs,
    )
