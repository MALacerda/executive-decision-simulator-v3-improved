"""Company numbers on the Overview, and the check of each option against them."""
from pathlib import Path

import pandas as pd
import streamlit as st

from simulator import company as co

from .state import bind, value, ws
from .style import esc, html_block, usd

SAMPLE = Path(__file__).resolve().parents[1] / 'data' / 'example_company.xlsx'
SAMPLE_NAME = 'Example company (made up)'
cc = st.column_config


def _use(data):
    ws().company = data
    st.session_state.company_rev = st.session_state.get('company_rev', 0) + 1  # empties the upload box
    st.session_state.flash = f"Company numbers in use: {data['source']}."


def _remove():
    ws().company, ws().company_own = None, {}
    st.session_state.company_rev = st.session_state.get('company_rev', 0) + 1


def _own_changed(line, k):
    ws().set_company_own(line, value(k))


def company_headline():
    fig = ws().company_figures()
    known = [f'{label.lower()} {usd(fig[key])}' for label, key in
             (('Sales', co.SALES), ('Costs', 'Costs'), ('Operating profit', 'Profit'), ('Cash', co.CASH)) if fig[key] is not None]
    return ', '.join(known) if known else 'none yet'


def _lines_table():
    w, data = ws(), ws().company
    fig, lines = w.company_figures(), (data or {}).get('lines', {})
    if data:
        rows = [{'Line': n, 'From the file': lines.get(n, {}).get('now'), '12 months before': lines.get(n, {}).get('before'),
                 'In use': fig[n]} for n in co.LINES]
        number = cc.NumberColumn(format='localized')
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch',
                     column_config={c: number for c in ('From the file', '12 months before', 'In use')})
    html_block('<p class="section">My figures, from experience</p><p class="lede">'
               + ('Fill in a box to use your figure instead of the file. Empty it to go back.' if data else
                  'No file? Type what you know, for a full year.') + ' In $k.</p>')
    for col, line in zip(st.columns(len(co.LINES)), co.LINES):  # boxes, not table cells: no digit is ever lost
        k = f'company_own_{line}'
        own = w.company_own.get(line)
        col.number_input(line, key=bind(k, None if own is None else float(own)), value=None, step=1.0, format='%0.10g',
                         placeholder='from the file' if line in lines else 'not known',
                         on_change=_own_changed, args=(line, k))
    if fig['Costs'] is not None:
        html_block(f'<p class="lede">Total costs in use: <b>{usd(fig["Costs"])}</b> (cost of sales plus overheads).</p>')
    if fig['Profit'] is not None:
        margin = co.share(fig['Profit'], fig[co.SALES])
        html_block(f'<p class="lede">Operating profit in use: <b>{usd(fig["Profit"])}</b>'
                   + (f', {margin:.1f}% of sales' if margin is not None else '')
                   + '. That is sales, minus cost of sales, minus overheads.</p>')


def render_company():
    w, rev = ws(), st.session_state.get('company_rev', 0)
    data = w.company
    html_block('<p class="pad-sub">Your ideas are compared with these figures. Take them from a file, from your own '
               'experience, or both. Figures in $k.</p>')
    c1, c2 = st.columns(2)
    if c1.button('Use the example company', width='stretch', icon=':material/database:',
                 help='Two years of made-up monthly figures, to try the app with'):
        _use(co.read_workbook(SAMPLE, SAMPLE_NAME, sample=True))
        st.rerun()
    c2.download_button('Download it as a template (.xlsx)', SAMPLE.read_bytes(), file_name='example_company.xlsx',
                       width='stretch', icon=':material/download:',
                       mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    if not st.session_state.get('local', True):
        st.caption('Online demo: use made-up figures here. Real company figures belong in the app on your own computer.')
    up = st.file_uploader('Or upload your own file, in the format of the template', type=['xlsx'], key=f'company_file_{rev}')
    if up is not None:
        try:
            if up.size > co.MAX_BYTES:
                raise co.FileProblem('The file is larger than 5 MB. Keep only the Data sheet.')
            read = co.read_workbook(up, up.name)
        except co.FileProblem as e:
            st.error(f'Nothing was changed. {e}')
        else:
            found = ', '.join(f"{n.lower()} {usd(v['now'])}" for n, v in read['lines'].items())
            st.markdown(f"**{read['period']}:** {found}".replace('$', '\\$'))
            for n in read['notes']:
                st.caption(n)
            st.button('Use these numbers', type='primary', width='stretch', on_click=_use, args=(read,))
    if data:
        html_block(f'<p class="section">{esc(data["source"])}</p><p class="lede">{esc(data["period"])}</p>')
        for n in data['notes']:
            st.caption(n)
    _lines_table()
    if data and data['items']:
        with st.expander('Go deeper: what these totals are made of'):
            rows = [{'Line': i['line'], 'Item': i['item'], 'Amount': i['now'], '12 months before': i['before'],
                     'Change': None if i['before'] is None else i['now'] - i['before'],
                     'Change (%)': 100 * (i['now'] / i['before'] - 1) if i['before'] else None} for i in data['items']]
            st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch',
                         column_config={'Amount': cc.NumberColumn(format='localized'),
                                        '12 months before': cc.NumberColumn(format='localized'),
                                        'Change': cc.NumberColumn(format='localized'),
                                        'Change (%)': cc.NumberColumn(format='%+.1f%%')})
    if data or w.company_own:
        st.button('Remove the company numbers', on_click=_remove)


def sense_list(lines):
    return '<ul>' + ''.join(f'<li{" class=red" if stands_out else ""}>{esc(t)}</li>' for t, stands_out in lines) + '</ul>'


def render_check(rows):
    """Explore: every option beside the company's own figures."""
    w = ws()
    fig = w.company_figures()
    html_block('<p class="section">Does it make sense with your numbers?</p>')
    if all(v is None for v in fig.values()):
        html_block('<p class="lede">Add company numbers on the Overview, from a file or from experience, and each '
                   'option is compared with your sales, profit and cash.</p>')
        return
    sample = w.company and w.company['sample']
    html_block(f'<p class="lede">After the stress test, against {esc("the made-up example company" if sample else "your company")}'
               f': {esc(company_headline())}.</p>')
    checks = [co.compare(r, fig) for r in rows]
    names = {'invest_cash': 'Invest, % of cash', 'benefit_sales': 'Benefit, % of sales',
             'benefit_profit': 'Benefit, % of profit', 'downside_profit': 'Downside, % of profit',
             'cash_left': 'Cash left at worst'}
    df = pd.DataFrame(checks).rename(columns=names).dropna(axis=1, how='all')
    cash = [c for c in ('Cash left at worst',) if c in df]
    st.dataframe(df.style.format(usd, subset=cash) if cash else df, hide_index=True, width='stretch',
                 column_config={**{c: cc.NumberColumn(format='%.1f%%') for c in names.values() if c != 'Cash left at worst'},
                                'Cash left at worst': cc.NumberColumn(help='Cash, minus the investment, minus the downside')})
    for r in rows:
        out = [t for t, flag in w.sense_for(r) if flag]
        if out:
            html_block(f'<div class="gate open"><b>{esc(r["Option"])}</b>{sense_list([(t, False) for t in out])}</div>')


def render_cost_check():
    """Costs: the idea's cost items beside its own investment and the company's yearly costs."""
    lines = ws().cost_sense()
    if not lines:
        return
    html_block('<p class="section">Do these costs make sense?</p>')
    if len(ws().work.options) > 1 and ws().selected_row() is None:
        st.caption('Choose a focus option in Explore to compare these costs with its investment.')
    if not ws().has_company():
        st.caption('Add company numbers on the Overview to compare these costs with what the company spends in a year.')
    html_block(f'<div class="gate">{sense_list(lines)}</div>')


def render_reality():
    """Reality Check: what the benefit would ask of the real business."""
    w = ws()
    rows = w.option_rows()
    if not rows:
        return
    html_block('<p class="section">Is the benefit realistic?</p>')
    if not w.has_company():
        html_block('<p class="lede">Add company numbers on the Overview to see what the business would have to do '
                   'for the benefit to come true.</p>')
        return
    lines = w.sense()
    if not lines:
        html_block('<p class="lede">Choose a focus option in Explore to check it against your numbers.</p>')
        return
    name = (w.selected_row() or rows[0])['Option']
    html_block(f'<div class="gate"><b>{esc(name)}</b>{sense_list(lines)}</div>')
