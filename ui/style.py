"""The look of the app: one stylesheet and a few small HTML pieces.

Colours carry meaning and nothing else: ink for the instrument, red for adverse
or blocked, green for favourable or supported, amber for open. Change them here
and in .streamlit/config.toml together.
"""
import html

import streamlit as st

INK = '#1B2A4A'
TEXT = '#1B2333'
MUTED = '#5B6577'
RULE = '#D6DBE3'
PAPER = '#FFFFFF'
CANVAS = '#F1F3F6'
ADVERSE = '#A8322D'
FAVOURABLE = '#2F6E4F'
OPEN = '#9A6A12'
NEUTRAL = '#8A94A6'
RISK = '#DDB0AC'  # a possible downside: a tint of red, never as strong as an actual loss

SERIF = "'IBM Plex Serif', Georgia, serif"
SANS = "'IBM Plex Sans', 'Segoe UI', Helvetica, Arial, sans-serif"

CSS = f"""
<style>
/* Text classes are written '.stMarkdown p.name': Streamlit styles paragraphs itself, and a single class loses to it. */
:root {{ --ink:{INK}; --text:{TEXT}; --muted:{MUTED}; --rule:{RULE}; --paper:{PAPER};
        --adverse:{ADVERSE}; --favourable:{FAVOURABLE}; --open:{OPEN}; }}

.block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1380px; }}
/* layouts below adapt to the width of the page area, not the window: the sidebar can be open or closed */
[data-testid="stMain"] {{ container: page / inline-size; }}
@container page (max-width: 1000px) {{ .block-container {{ padding-left: 2rem; padding-right: 2rem; }} }}
[data-testid="stSidebar"] {{ border-right: 1px solid var(--rule); }}
[data-testid="stSidebarContent"] {{ padding-top: .4rem; }}
[data-testid="stSidebar"] hr {{ margin: .4rem 0; }}

/* figures line up in columns everywhere */
body, .stApp {{ font-variant-numeric: tabular-nums; }}
h1, h2, h3, h4 {{ letter-spacing: -0.01em; }}
[data-testid="stHeadingWithActionElements"] a {{ display: none; }}

/* ---------- sidebar identity ---------- */
.stMarkdown p.brand {{ font-family: {SERIF}; font-size: 1.32rem; font-weight: 600; color: var(--ink);
          line-height: 1.2; margin: 0 0 .25rem; }}
.stMarkdown p.motto {{ font-family: {SERIF}; font-style: italic; color: var(--muted); font-size: .92rem;
          line-height: 1.45; margin: 0 0 .4rem; }}
.stMarkdown p.side-q {{ color: var(--muted); font-size: .86rem; line-height: 1.45; margin: -.2rem 0 .6rem; }}
.stMarkdown p.saved {{ color: var(--muted); font-size: .8rem; display: flex; align-items: center; gap: .4rem; }}
.saved i {{ width: .5rem; height: .5rem; border-radius: 50%; background: var(--favourable); display: inline-block; }}
.saved i {{ flex: none; }}
.saved.warn i {{ background: var(--open); }}

/* ---------- masthead ---------- */
.mast {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 2rem;
         padding-bottom: .9rem; margin-bottom: 1rem; border-bottom: 2px solid var(--ink); }}
.mast h1 {{ font-family: {SERIF}; font-weight: 600; font-size: 2.05rem; line-height: 1.1;
            color: var(--ink); margin: 0; padding: 0; }}
.mast p {{ margin: .35rem 0 0; color: var(--muted); font-size: .95rem; }}
.mast .where {{ color: var(--muted); font-size: .85rem; text-align: right; white-space: nowrap; }}

/* ---------- presentation box (Overview) ---------- */
.hero {{ background: linear-gradient(135deg, {INK} 0%, #24365C 100%); padding: 1.9rem 2.2rem 1.85rem;
         border-radius: 10px; border-left: 5px solid #C8A252; margin-bottom: 1.25rem;
         box-shadow: 0 8px 24px rgba(27,42,74,0.14); }}
.hero-eyebrow {{ text-transform: uppercase; letter-spacing: .12em; font-size: .74rem; font-weight: 600;
                 color: #E2C788; margin-bottom: .55rem; }}
.stMarkdown .hero h1 {{ font-family: {SERIF}; font-weight: 600; font-size: 2.05rem; line-height: 1.18;
                        color: #FFFFFF; margin: 0 0 .65rem; padding: 0; max-width: 44rem; }}
.stMarkdown p.hero-sub {{ font-size: .98rem; line-height: 1.55; color: #D8E0EE; margin: 0; max-width: 44rem; }}
@container page (max-width: 700px) {{
  .hero {{ padding: 1.4rem 1.5rem; }}
  .stMarkdown .hero h1 {{ font-size: 1.6rem; }}
}}

/* ledger band: the four facts that frame every screen */
.ledger {{ display: grid; grid-template-columns: 1fr 1.45fr 1.45fr 1.2fr; background: var(--paper);
           border: 1px solid var(--rule); border-radius: 8px; margin: 0 0 1rem; box-shadow: 0 2px 10px rgba(27,42,74,0.05); }}
.ledger > div {{ padding: .7rem 1rem .75rem; border-left: 1px solid var(--rule); min-width: 0; }}
.ledger > div:first-child {{ border-left: 0; }}
.ledger small {{ display: block; color: var(--muted); font-size: .78rem; margin-bottom: .15rem; }}
.ledger b {{ display: block; font-weight: 500; font-size: .98rem; color: var(--text); line-height: 1.35;
             overflow: hidden; text-overflow: ellipsis; }}
.ledger .is-blocked {{ box-shadow: inset 3px 0 0 var(--adverse); }}
.ledger .is-blocked b {{ color: var(--adverse); }}
.ledger .is-open b {{ color: var(--open); }}
.ledger .is-clear b {{ color: var(--favourable); }}

/* the situation sentence that opens each screen */
.stMarkdown .situation, .situation {{ font-family: {SERIF}; font-size: 1.42rem; line-height: 1.38; color: var(--text);
              margin: .3rem 0 .9rem; max-width: 46rem; font-weight: 400; }}
.stMarkdown .situation + p.lede {{ margin-top: -.55rem; }}
.situation strong {{ font-weight: 600; color: var(--ink); }}
.situation .red {{ color: var(--adverse); font-weight: 600; }}
.stMarkdown p.lede {{ color: var(--muted); font-size: .9rem; margin: 0 0 1rem; max-width: 46rem; line-height: 1.5; }}
.stMarkdown p.section {{ font-family: {SERIF}; font-weight: 600; font-size: 1.08rem; color: var(--ink);
            margin: .5rem 0 .15rem; }}
.stMarkdown p.section + p.lede {{ margin-bottom: .6rem; }}

/* ---------- status marks ---------- */
.pill {{ display: inline-block; font-size: .8rem; font-weight: 500; padding: .12rem .55rem;
         border-radius: 999px; border: 1px solid currentColor; line-height: 1.4; white-space: nowrap; }}
.pill.blocked {{ color: var(--adverse); background: #F8EDEC; }}
.pill.open {{ color: var(--open); background: #FBF4E6; }}
.pill.clear {{ color: var(--favourable); background: #EBF3EE; }}
.pill.none {{ color: var(--muted); background: #F4F6F9; }}
.dots {{ display: inline-flex; gap: 3px; vertical-align: middle; margin-right: .5rem; }}
.dots i {{ width: 9px; height: 9px; border-radius: 50%; background: #DCE1E8; display: inline-block; }}
.dots i.a {{ background: var(--adverse); }}
.dots i.f {{ background: var(--favourable); }}

/* gate: where the conditions stand (Reality Check, Act) */
.gate {{ background: var(--paper); border: 1px solid var(--rule); border-left: 4px solid var(--muted);
         padding: .8rem 1rem; margin: .2rem 0 1rem; border-radius: 4px; }}
.gate.blocked {{ border-left-color: var(--adverse); }}
.gate.open {{ border-left-color: var(--open); }}
.gate.clear {{ border-left-color: var(--favourable); }}
.gate b {{ font-weight: 600; }}
.gate.blocked b {{ color: var(--adverse); }}
.gate.open b {{ color: var(--open); }}
.gate.clear b {{ color: var(--favourable); }}
.gate ul {{ margin: .35rem 0 0 1.1rem; padding: 0; }}
.gate li {{ margin: .1rem 0; }}
.gate p {{ margin: 0; }}
.gate li.red {{ color: var(--adverse); }}

/* ---------- overview board ---------- */
/* header and rows share one grid, so they always line up */
.board-head, [class*="st-key-boardrow"] [data-testid="stHorizontalBlock"] {{
    display: grid; grid-template-columns: 3fr 1.35fr 2.65fr 1.6fr .8fr .8fr; gap: 0 1rem; align-items: center; }}
.board-head {{ color: var(--muted); font-size: .8rem; padding: 0 0 .4rem; border-bottom: 1px solid var(--ink); }}
[class*="st-key-boardrow"] [data-testid="stColumn"] {{ width: auto; min-width: 0; }}
/* Streamlit pulls text blocks up by 1rem to cancel a paragraph margin; the board has none, so its rows collapsed */
[data-testid="stMarkdownContainer"]:has(> .board-head),
[data-testid="stMarkdownContainer"]:has(> .flush),
[class*="st-key-boardrow"] .stMarkdown [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
[class*="st-key-boardrow"] .stMarkdown p {{ margin: 0; line-height: 1; }}
.narrow-only {{ display: none; }}
.area-name {{ font-family: {SERIF}; font-weight: 600; font-size: 1.05rem; color: var(--ink); line-height: 1.25; }}
.area-q {{ color: var(--muted); font-size: .8rem; line-height: 1.35; margin-top: .1rem; }}
.cell {{ font-size: .92rem; line-height: 1.35; color: var(--text); }}
.cell small {{ color: var(--muted); }}
.nowrap {{ white-space: nowrap; }}
.row-rule {{ border: 0; border-top: 1px solid var(--rule); margin: .15rem 0 .2rem; }}
[class*="st-key-boardrow"] {{ border-bottom: 1px solid var(--rule); padding: .6rem 0; }}
.st-key-board {{ gap: 0; }}
/* narrow page: each area becomes a small block instead of six squeezed columns */
@container page (max-width: 900px) {{
  .board-head {{ display: none; }}
  .st-key-board {{ border-top: 1px solid var(--ink); }}
  [class*="st-key-boardrow"] [data-testid="stHorizontalBlock"] {{
      grid-template-columns: minmax(8.5rem, 1fr) minmax(0, 1.6fr) 5.5rem; gap: .4rem 1rem; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(1) {{ grid-area: 1 / 1 / 2 / 3; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(6) {{ grid-area: 1 / 3 / 2 / 4; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(2) {{ grid-area: 2 / 1 / 3 / 2; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(3) {{ grid-area: 2 / 2 / 3 / 4; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(4) {{ grid-area: 3 / 1 / 4 / 2; }}
  [class*="st-key-boardrow"] [data-testid="stColumn"]:nth-child(5) {{ grid-area: 3 / 2 / 4 / 4; }}
  .narrow-only {{ display: inline; }}
  .ledger {{ grid-template-columns: 1fr 1fr; }}
  .ledger > div:nth-child(3) {{ border-left: 0; }}
  .ledger > div:nth-child(n+3) {{ border-top: 1px solid var(--rule); }}
}}

/* ---------- steps: always all in view ---------- */
.st-key-navrow [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; }}
.st-key-navrow [data-testid="stColumn"] {{ min-width: 0; flex: 1 1 auto; }}
.st-key-navrow [data-testid="stColumn"]:last-child {{ flex: 0 0 11rem; }}
@container page (max-width: 780px) {{
  .st-key-navrow [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; }}
  .st-key-navrow [data-testid="stColumn"]:nth-child(n) {{ flex: 1 1 100%; width: 100%; }}
}}

/* small tag: this is example data */
.tag {{ font-family: {SANS}; font-size: .7rem; font-weight: 500; color: var(--muted); border: 1px solid var(--rule);
        border-radius: 3px; padding: 0 .3rem; white-space: nowrap; }}

/* ---------- cost exposure ---------- */
.exposure {{ background: var(--paper); border: 1px solid var(--rule); border-radius: 8px; padding: 1rem 1.1rem; box-shadow: 0 2px 10px rgba(27,42,74,0.05); }}
.exposure .figs {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: .9rem; }}
.exposure small {{ display: block; color: var(--muted); font-size: .8rem; }}
.exposure .n {{ font-family: {SERIF}; font-size: 1.55rem; font-weight: 500; color: var(--ink); line-height: 1.2; }}
.exposure .bar {{ position: relative; height: 14px; background: #EEF1F5; border-radius: 2px; overflow: hidden; }}
.exposure .bar span {{ position: absolute; top: 0; bottom: 0; }}
.exposure .k {{ background: var(--ink); }}
.exposure .lo {{ background: #6F7E99; }}
.exposure .hi {{ background: repeating-linear-gradient(135deg, #B8C1D1 0 4px, #DDE2EA 4px 8px); }}
.exposure .legend {{ display: flex; gap: 1.2rem; font-size: .8rem; color: var(--muted); margin-top: .5rem; }}
.exposure .legend i {{ display: inline-block; width: 10px; height: 10px; margin-right: .35rem; vertical-align: -1px; }}

/* ---------- widgets ---------- */
.stButton button, .stDownloadButton button {{ font-weight: 500; }}
[data-testid="stExpander"] details {{ background: var(--paper); }}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {{ background: var(--paper); }}
[data-testid="stSegmentedControl"] button p {{ font-size: .88rem; }}
[data-testid="stTextArea"] textarea {{ background: var(--paper); line-height: 1.5; }}
[data-testid="stSidebar"] [data-testid="stTextArea"] textarea {{ background: var(--paper); }}

/* scratch pad sits on paper, like a notepad beside the file */
.stMarkdown p.pad-title {{ font-family: {SERIF}; font-weight: 600; font-size: 1.15rem; color: var(--ink); margin: 0; }}
.stMarkdown p.pad-sub {{ color: var(--muted); font-size: .84rem; margin: .15rem 0 .6rem; line-height: 1.45; }}

/* the brief on screen: a sheet of paper inside the dialog */
.sheet {{ background: #fff; border: 1px solid var(--rule); padding: 1.6rem 1.8rem; border-radius: 2px; }}
.sheet .bd {{ margin: 0 auto; }}
.sheet .bd dl, .sheet .bd dd, .sheet .bd dt {{ padding: 0; margin: 0; }}
.sheet .bd h1, .sheet .bd h2 {{ padding-top: 0; padding-left: 0; }}
.sheet .bd ul {{ padding-left: 14pt; }}

</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x))


def usd(x):
    """Plain-text money in $k for HTML (no Markdown escaping)."""
    if x is None:
        return '–'
    x = float(x)
    sign = '-' if x < 0 else ''  # a loss reads -$32k
    return f'{sign}${abs(x):,.0f}k' if x.is_integer() else f'{sign}${abs(x):,.1f}k'


GATE_CLASS = {'Blocked': 'blocked', 'Open items': 'open'}


def gate_class(headline):
    if headline in GATE_CLASS:
        return GATE_CLASS[headline]
    return 'clear' if headline.startswith('All') else 'none'


def pill(text, kind):
    return f'<span class="pill {kind}">{esc(text)}</span>'


def dots(signals):
    marks = ''.join(f'<i class="{"a" if s == "Adverse" else "f" if s == "Favorable" else ""}"></i>' for s in signals)
    return f'<span class="dots">{marks}</span>'


def html_block(markup):
    st.markdown(markup, unsafe_allow_html=True)
