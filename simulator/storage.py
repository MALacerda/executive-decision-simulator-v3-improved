"""Automatic saving on this computer, so work survives a closed tab, a flat battery or a power cut.

The file lives in the user's home folder (not in the app folder, and never online):
    Windows: C:\\Users\\<you>\\.decision_simulator\\autosave.json
    Mac:     /Users/<you>/.decision_simulator/autosave.json
Set DECISION_SIM_HOME to use another folder.
"""
import json
import os
from datetime import datetime
from pathlib import Path

from .workspace import Workspace


def folder() -> Path:
    return Path(os.environ.get('DECISION_SIM_HOME') or Path.home() / '.decision_simulator')


def autosave_path() -> Path:
    return folder() / 'autosave.json'


def _write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)  # all-or-nothing: a power cut never leaves half a file


def save(ws: Workspace):
    """Write the workspace if it changed. Returns the time of the last save, or None if saving failed."""
    text = ws.to_json()
    path = autosave_path()
    try:
        if not path.exists() or path.read_text(encoding='utf-8') != text:
            _write(path, text)
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def load():
    """(workspace or None, message or None). A damaged file is set aside, never deleted."""
    path = autosave_path()
    if not path.exists():
        return None, None
    try:
        return Workspace.from_json(path.read_text(encoding='utf-8')), None
    except (OSError, ValueError, json.JSONDecodeError):
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        try:
            path.rename(path.with_name(f'autosave-damaged-{stamp}.json'))
        except OSError:
            pass
        return None, 'The last autosave could not be read, so it was set aside and a fresh workspace was started.'


def _content(ws: Workspace):
    """What the executive entered, leaving out where they are and which screens they opened."""
    raw = ws.to_dict()
    for area in raw['areas'].values():
        area.pop('visited')
    return raw['scratch'], raw['areas'], raw['company'], raw['company_own']


def keep_copy(ws: Workspace, reason='reset'):
    """Before work is replaced, keep it as autosave-before-<reason>-<date>-<time>.json.

    Every copy gets its own name, so a later one never overwrites an earlier one.
    Returns the file name, or None when there is only the untouched starting example.
    Raises OSError if the copy cannot be written: the caller must then change nothing.
    """
    if _content(ws) == _content(Workspace()):
        return None
    stem = f'autosave-before-{reason}-{datetime.now():%Y%m%d-%H%M%S}'
    path, n = folder() / f'{stem}.json', 2
    while path.exists():
        path, n = folder() / f'{stem}-{n}.json', n + 1
    _write(path, ws.to_json())
    return path.name
