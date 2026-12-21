import base64
from datetime import date
from functools import lru_cache
from pathlib import Path

import streamlit as st

from simulator import brief_fits, build_brief, build_brief_html, build_summary, build_summary_html
from simulator.brief import BRIEF_STYLE, build_brief_body, build_summary_body
from simulator.catalog import AREAS, BRIEF_MAX_MINUTES

from .state import ws

FONTS = Path(__file__).resolve().parents[1] / 'static' / 'fonts'
EMBED = [('IBM Plex Sans', 'ibm-plex-sans-latin-400-normal', 400, 'normal'),
         ('IBM Plex Sans', 'ibm-plex-sans-latin-500-normal', 500, 'normal'),
         ('IBM Plex Sans', 'ibm-plex-sans-latin-600-normal', 600, 'normal'),
         ('IBM Plex Serif', 'ibm-plex-serif-latin-400-italic', 400, 'italic'),
         ('IBM Plex Serif', 'ibm-plex-serif-latin-600-normal', 600, 'normal')]


@lru_cache(maxsize=1)
def embedded_fonts():
    """The fonts inside the downloaded brief, so it looks right on any computer, offline."""
    css = []
    for family, name, weight, style in EMBED:
        path = FONTS / f'{name}.woff2'
        if path.exists():
            data = base64.b64encode(path.read_bytes()).decode('ascii')
            css.append(f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:{style};"
                       f"src:url(data:font/woff2;base64,{data}) format('woff2');}}")
    return ''.join(css)


def today():
    d = date.today()
    return f'{d.day} {d:%B %Y}'


def _sheet(text, body, page, name, advice):
    minutes, fits = brief_fits(text)
    if fits:
        st.caption(f'About {minutes:.1f} minutes to read (target: under {BRIEF_MAX_MINUTES:.0f}).')
    else:
        st.warning(f'About {minutes:.1f} minutes to read, over the {BRIEF_MAX_MINUTES:.0f}-minute target. {advice}')
    st.html(f'<style>{BRIEF_STYLE}</style><div class="sheet">{body}</div>')
    c1, c2 = st.columns([1.4, 1])
    c1.download_button('Download to print or save as PDF', page, file_name=f'Brief_{name}.html', mime='text/html',
                       type='primary', width='stretch', icon=':material/print:',
                       help='Opens in any browser. Use Print, then Save as PDF.')
    c2.download_button('Plain text (.txt)', text, file_name=f'brief_{name}.txt', mime='text/plain',
                       width='stretch', icon=':material/notes:')


@st.dialog('Working brief', width='large')
def open_brief():
    w = ws()
    name = ''.join(ch if ch.isalnum() else '_' for ch in w.area).strip('_')
    _sheet(build_brief(w), build_brief_body(w, today()), build_brief_html(w, today(), embedded_fonts()), name,
           'Shorten your notes, concerns or the number of options.')


@st.dialog('Company brief', width='large')
def open_summary():
    w = ws()
    if not any(w.worked_on(a) for a in AREAS):
        st.info('Nothing here is yours yet, so there is nothing to summarise. Change a figure in any area, '
                'or test an idea in the scratch pad. Example figures never go into this brief.')
        return
    _sheet(build_summary(w), build_summary_body(w, today()), build_summary_html(w, today(), embedded_fonts()),
           'company', 'Shorten the problem or action texts.')
