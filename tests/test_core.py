"""Core checks (no screens): run with  python -m pytest"""
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from simulator import Workspace, company, brief_fits, build_brief, build_brief_html, build_summary, build_summary_html, storage
from simulator.catalog import AREAS, CHALLENGED, EXAMPLE_NOTES, SUPPORTED, UNRESOLVED, WORK_PHASES
from simulator.engine import condition_status, cost_summary, parse_notes, variance


# ---------- calculations ----------
def test_variance_signals():
    assert variance(100, 110)['signal'] == 'Favorable'
    assert variance(100, 110, higher_is_better=False)['signal'] == 'Adverse'
    assert variance(100, 100)['signal'] == 'On target'
    assert variance(0, -1.8)['variance_pct'] is None  # no % against a zero plan


def _cond(status, critical=False, statement='x'):
    return dict(statement=statement, status=status, critical=critical)


def test_condition_status_names_blockers_instead_of_a_verdict():
    head, detail, blockers = condition_status([_cond(SUPPORTED), _cond(UNRESOLVED, True, 'Client signs')])
    assert head == 'Blocked' and 'Client signs' in detail and len(blockers) == 1
    assert condition_status([_cond(SUPPORTED), _cond(CHALLENGED)])[0] == 'Open items'
    assert condition_status([_cond(SUPPORTED)])[0] == 'All stated conditions supported'
    assert condition_status([])[0] == 'No conditions recorded'


def test_cost_summary_keeps_certainty_apart():
    costs = [dict(name='a', kind='Known', low=20, high=20), dict(name='b', kind='Estimated', low=40, high=60),
             dict(name='c', kind='Qualitative', low=None, high=None)]
    assert cost_summary(costs) == (20, 40, 60, ['c'])


# ---------- notes reader ----------
def test_notes_reader_reads_every_format_and_guesses_nothing():
    p = parse_notes(EXAMPLE_NOTES)
    assert p['problem'].startswith('Main customer') and p['approach'].startswith('Modify')
    assert len(p['concerns']) == 2 and len(p['metrics']) == 1 and len(p['options']) == 1
    assert [c['critical'] for c in p['conditions']] == [False, True]
    assert p['conditions'][1]['dimension'] == 'Stakeholder'
    assert [(c['kind'], c['low'], c['high']) for c in p['costs']] == [
        ('Known', 20, 20), ('Estimated', 40, 60), ('Qualitative', None, None)]
    assert p['unread'] == ['Call with Operations & Commercial leads']


def test_notes_reader_aliases_go_to_the_right_place():
    # single-case files put these in the wrong boxes
    p = parse_notes('Goal: Cut logistics cost 10%\nThesis: consolidate carriers\nIssue: freight up 60%')
    assert (p['problem'], p['objective'], p['approach']) == (
        'freight up 60%', 'Cut logistics cost 10%', 'consolidate carriers')


def test_notes_reader_skips_malformed_lines():
    p = parse_notes('Option: Only a name\nCost: X | sometimes | 5\nMetric: Yield | abc | 3')
    assert p['options'] == [] and p['costs'] == [] and p['metrics'] == []
    assert len(p['unread']) == 3


def test_apply_notes_adds_without_duplicates():
    ws = Workspace()
    ws.set_area('Operations')
    first = ws.apply_notes(parse_notes(EXAMPLE_NOTES))
    again = ws.apply_notes(parse_notes(EXAMPLE_NOTES))
    assert first > 0 and again == 0
    assert ws.work.problem.startswith('Main customer')


# ---------- workspace ----------
def test_every_area_starts_with_figures_options_conditions_costs():
    ws = Workspace()
    for area in AREAS:
        a = ws.areas[area]
        assert a.metrics and a.options and a.conditions and a.costs, area
        assert condition_status(a.conditions)[0] == 'Blocked'  # each example has one open critical


def test_areas_keep_their_own_work():
    ws = Workspace()
    ws.open_area('Operations')
    ws.set_note('ops note')
    ws.select_option(ws.work.options[0]['id'])
    ws.open_area('Finance & Cash')
    assert ws.note() == '' and ws.work.selected_option is None
    ws.open_area('Operations')
    assert ws.note() == 'ops note' and ws.selected_row()['Option'] == 'Add shift'


def test_table_edits_map_to_the_right_rows():
    ws = Workspace()
    ids = [c['id'] for c in ws.work.conditions]
    added, deleted = ws.apply_table_edits(
        'conditions', ids,
        edited={1: {'status': SUPPORTED}, 2: {'statement': ''}},   # empty statement is refused
        added=[{'statement': 'Customs clears parts in 5 days', 'critical': True}, {'critical': False}],
        deleted=[0])
    rows = ws.work.conditions
    assert (added, deleted) == (1, 1)
    assert rows[0]['id'] == ids[1] and rows[0]['status'] == SUPPORTED
    assert rows[1]['statement']  # kept its old text
    assert rows[-1]['statement'] == 'Customs clears parts in 5 days' and rows[-1]['critical']


def test_bad_values_are_cleaned():
    ws = Workspace()
    ids = [o['id'] for o in ws.work.options]
    ws.apply_table_edits('options', ids, edited={0: {'investment': -50, 'funding': 'Crypto', 'months': 'abc'}})
    o = ws.work.options[0]
    assert o['investment'] == 0 and o['funding'] == 'Internal cash' and o['months'] == 3
    cid = [c['id'] for c in ws.work.costs]
    ws.apply_table_edits('costs', cid, edited={1: {'low': 90, 'high': 30}})
    assert (ws.work.costs[1]['low'], ws.work.costs[1]['high']) == (30, 90)
    ws.set_stress(benefit=9, downside=-1)
    assert (ws.work.benefit_factor, ws.work.downside_factor) == (1.5, 0.0)


def test_deleting_the_focus_option_clears_the_focus():
    ws = Workspace()
    ws.select_option(ws.work.options[0]['id'])
    ws.apply_table_edits('options', [o['id'] for o in ws.work.options], deleted=[0])
    assert ws.work.selected_option is None


def test_overview_covers_every_area():
    rows = Workspace().overview()
    assert [r['Area'] for r in rows] == list(AREAS)
    assert rows[0]['Largest adverse gap'].startswith('Scrap rate')  # biggest by size, either direction


# ---------- save / load ----------
def test_save_and_load_round_trip():
    ws = Workspace()
    ws.open_area('Suppliers & Procurement')
    ws.apply_notes(parse_notes(EXAMPLE_NOTES))
    ws.apply_table_edits('options', [o['id'] for o in ws.work.options], deleted=[1])
    ws.select_option(ws.work.options[-1]['id'])
    ws.set_note('checked with buyer')
    ws.set_stress(0.8, 1.2)
    again = Workspace.from_json(ws.to_json())
    assert again.to_dict() == ws.to_dict()
    assert build_brief(again) == build_brief(ws)


def test_imports_a_single_case_into_the_open_area():
    case = {'challenge': 'Spec change', 'objective': 'Hold delivery', 'approach': 'Modify tooling',
          'concerns': ['Lead time'], 'selected_alternatives': ['Hybrid approach'],
          'costs': [{'name': 'Engineering', 'kind': 'Known', 'low': 20000, 'high': 20000}],
          'conditions': [{'dimension': 'Stakeholder', 'statement': 'Customer approves', 'status': 'Unresolved',
                          'critical': True, 'mitigation_action': 'Bench test'}]}
    ws = Workspace()
    ws.set_area('Clients & Demand')
    ws = Workspace.from_dict(json.loads(json.dumps(case)), into=ws)
    assert ws.area == 'Clients & Demand' and ws.work.problem == 'Spec change'
    assert ws.work.costs[-1]['low'] == 20  # dollars -> $k
    assert ws.work.conditions[-1]['action'] == 'Bench test'
    assert 'Hybrid approach' in [o['name'] for o in ws.work.options]


def test_rejects_unknown_files():
    with pytest.raises(ValueError):
        Workspace.from_dict({'case': 'Procurement'})  # unknown format


def test_autosave_survives_and_sets_damaged_files_aside(tmp_path, monkeypatch):
    monkeypatch.setenv('DECISION_SIM_HOME', str(tmp_path))
    ws = Workspace()
    ws.set_note('remember this', WORK_PHASES[0])
    assert storage.save(ws) is not None
    loaded, msg = storage.load()
    assert msg is None and loaded.to_dict() == ws.to_dict()
    storage.autosave_path().write_text('{ broken', encoding='utf-8')
    loaded, msg = storage.load()
    assert loaded is None and 'set aside' in msg
    assert any(p.name.startswith('autosave-damaged-') for p in tmp_path.iterdir())


# ---------- brief ----------
def test_brief_is_deterministic_short_and_names_blockers():
    text = build_brief(Workspace())
    assert text == build_brief(Workspace())
    assert brief_fits(text)[1]
    assert 'Blocked by:' in text and 'not a ranking' in text
    assert 'Not examined' in text  # skipped phases are reported, not inferred


def test_typeset_brief_states_the_same_facts_and_escapes_text():
    ws = Workspace()
    ws.set_frame(problem='Margin <squeeze> & FX')
    page = build_brief_html(ws, '1 January 2027')
    assert page.startswith('<!DOCTYPE html>') and '1 January 2027' in page
    assert 'Blocked by 1 critical condition' in page and 'Facts, not a ranking' in page
    assert 'Margin &lt;squeeze&gt; &amp; FX' in page and '<squeeze>' not in page
    assert 'Not examined' in page and 'does not decide' in page
    assert build_brief_html(ws, 'x') == build_brief_html(ws, 'x')  # deterministic


def test_notes_reader_leaves_doubtful_lines_alone():
    p = parse_notes('Result: we won the bid\nOption: X | 10 | 20 | 5 | 2.5')
    assert p['objective'] is None and p['options'] == []
    assert len(p['unread']) == 2


def test_older_workspace_files_still_open_and_newer_ones_are_named():
    ws = Workspace()
    ws.set_frame(problem='Freight up 60%')
    old = ws.to_dict()
    old['version'] = 7
    assert Workspace.from_dict(old).work.problem == 'Freight up 60%'
    old['version'] = 99
    with pytest.raises(ValueError, match='newer version'):
        Workspace.from_dict(old)


@pytest.mark.parametrize('figure', ['1,200', '2.500', '1.200,50', '1,200,000', '1 200', "1'200", 'nan', 'inf', '2m'])
def test_notes_reader_never_guesses_a_doubtful_figure(figure):
    lines = [f'Option: Plant | {figure} | 90 | 30 | 6', f'Metric: Units | {figure} | 90',
             f'Cost: Line | known | {figure}', f'Cost: Line | estimated | {figure}-{figure}']
    p = parse_notes('\n'.join(lines))
    assert p['options'] == [] and p['metrics'] == [] and p['costs'] == []
    assert p['unread'] == lines and p['unclear'] == lines


def test_notes_reader_still_reads_plain_figures():
    p = parse_notes('Option: A | 1200 | 2500.5 | 0,125 | 6\nMetric: FX | 0 | -1,8\nCost: B | known | $20k\n'
                    'Cost: C | estimated | 1200 to 1500\nJust a thought')
    o = p['options'][0]
    assert (o['investment'], o['benefit'], o['downside']) == (1200, 2500.5, 0.125)
    assert p['metrics'][0]['actual'] == -1.8
    assert [(c['low'], c['high']) for c in p['costs']] == [(20, 20), (1200, 1500)]
    assert p['unread'] == ['Just a thought'] and p['unclear'] == []


def test_safety_copies_never_overwrite_each_other(tmp_path, monkeypatch):
    monkeypatch.setenv('DECISION_SIM_HOME', str(tmp_path))
    names = []
    for text in ('first plan', 'second plan'):  # same second, different work
        ws = Workspace()
        ws.set_frame(problem=text)
        names.append(storage.keep_copy(ws))
    kept = [Workspace.from_json((tmp_path / n).read_text(encoding='utf-8')).work.problem for n in names]
    assert kept == ['first plan', 'second plan']
    untouched = Workspace()
    untouched.open_area('Operations')
    assert storage.keep_copy(untouched) is None  # only looked around: nothing to keep


# ---------- starting it ----------
ROOT = Path(__file__).resolve().parents[1]


def test_first_start_never_waits_for_an_email_address():
    assert 'showEmailPrompt = false' in (ROOT / '.streamlit' / 'config.toml').read_text(encoding='utf-8')


@pytest.mark.skipif(sys.platform == 'win32', reason='runs the Mac start script')
@pytest.mark.parametrize('installed, online', [(False, True), (True, True), (True, False)])
def test_start_script_installs_updates_and_still_starts_offline(tmp_path, installed, online):
    """A stand-in Python records what the script does; nothing is downloaded."""
    script = tmp_path / 'start.command'
    shutil.copy(ROOT / 'Start Simulator (Mac).command', script)
    shutil.copy(ROOT / 'requirements.txt', tmp_path)
    fake = tmp_path / 'bin' / 'python3.13'
    fake.parent.mkdir()
    fake.write_text('#!/bin/bash\necho "$*" >> "$LOG"\n'
                    'case "$*" in\n'
                    '  "-m venv .venv") mkdir -p .venv/bin; cp "$0" .venv/bin/python;;\n'
                    '  *"pip install -r"*) [ -n "$ONLINE" ];;\n'
                    '  *"import pandas"*) [ -n "$INSTALLED" ];;\nesac\n')
    fake.chmod(0o755)
    (tmp_path / '.venv' / 'bin').mkdir(parents=True)  # what a closed window leaves behind
    shutil.copy(fake, tmp_path / '.venv' / 'bin' / 'python')
    log = tmp_path / 'log.txt'
    env = {**os.environ, 'PATH': f"{fake.parent}{os.pathsep}{os.environ['PATH']}", 'LOG': str(log),
           'INSTALLED': '1' if installed else '', 'ONLINE': '1' if online else ''}
    subprocess.run(['bash', str(script)], env=env, check=True, timeout=30)
    first = log.read_text()
    # an older install is updated, never just marked as up to date; without internet it starts as it is
    assert 'pip install -r requirements.txt' in first and 'streamlit run app.py' in first
    log.unlink()
    subprocess.run(['bash', str(script)], env=env, check=True, timeout=30)
    assert ('pip install' in log.read_text()) == (not online)  # set up once; an unfinished update is tried again
    if not online:
        assert '-m venv' not in log.read_text()  # the working install is kept
        return
    (tmp_path / 'requirements.txt').write_text('newpackage\n')
    env['INSTALLED'] = ''
    subprocess.run(['bash', str(script)], env=env, check=True, timeout=30)
    assert 'pip install -r requirements.txt' in log.read_text()  # an update with a new package installs it


def test_market_example_figures_agree_with_each_other():
    m = {x['name']: x for x in AREAS['Clients & Demand']['metrics']}
    for col in ('expected', 'actual'):
        share = 100 * m['Revenue ($k)'][col] / m['Reachable market ($k)'][col]
        assert round(share, 1) == m['Market share (%)'][col]


# ---------- ideas, examples, decision, company brief ----------
@pytest.mark.parametrize('text, expected', [
    ('Faster delivery, cost 30, benefit 75, downside 40, 1 month', ('Faster delivery', 30, 75, 40, 1)),
    ('New design for client B: invest $50k, benefit of 120.5k, loss 60 in 4 months', ('New design for client B', 50, 120.5, 60, 4)),
    ('Open a second shift takes 3 months, cost 110, gain 260, downside 0', ('Open a second shift', 110, 260, 0, 3)),
])
def test_ideas_are_read_in_plain_words(text, expected):
    o = parse_notes(f'Idea: {text}')['options'][0]
    assert (o['name'], o['investment'], o['benefit'], o['downside'], o['months']) == expected


@pytest.mark.parametrize('text, missing', [
    ('Faster delivery, cost 30, benefit 75, 1 month', 'downside'),
    ('Faster delivery, cost 1,200, benefit 75, downside 40, 1 month', 'cost'),
    ('Faster delivery, cost 1 200, benefit 75, downside 40, 1 month', 'cost'),
    ('Faster delivery, cost 2m, benefit 75, downside 40, 1 month', 'cost'),
    ('Faster delivery, cost 30, cost 35, benefit 75, downside 40, 1 month', 'cost'),
    ('Faster delivery, cost 30, benefit 75, downside 40, 2.5 months', 'months'),
    ('cost 30, benefit 75, downside 40, 1 month', 'a name'),
])
def test_an_incomplete_idea_is_never_filled_in(text, missing):
    p = parse_notes(f'Idea: {text}')
    assert p['options'] == [] and p['approach'] is None and p['unclear'] == [f'Idea: {text}']
    assert missing in p['needs'][f'Idea: {text}']


def test_an_idea_without_figures_is_the_thesis():
    assert parse_notes('Idea: sell to hospitals')['approach'] == 'sell to hospitals'


def test_example_rows_become_yours_by_editing_and_clearing_keeps_yours():
    ws = Workspace()
    n, total = ws.example_count()
    assert n == total and not ws.worked_on(ws.area)
    ws.go_to_phase(WORK_PHASES[1])  # looking around is not working on it
    assert not ws.worked_on(ws.area)
    ws.apply_table_edits('options', [o['id'] for o in ws.work.options], edited={0: {'investment': 111}})
    assert ws.example_count() == (n - 1, total) and ws.worked_on(ws.area)
    ws = Workspace.from_json(ws.to_json())
    assert ws.example_count() == (n - 1, total)
    ws.clear_examples()
    assert ws.example_count() == (0, 1) and ws.work.options[0]['investment'] == 111


def test_decision_is_recorded_and_flags_later_changes():
    ws = Workspace()
    ws.go_further('20 December 2026')
    ws = Workspace.from_json(ws.to_json())
    assert ws.decision_text() == 'You decided to go further on 20 December 2026.'
    ws.set_stress(benefit=0.5)
    assert 'changed since then' in ws.decision_text() and 'changed since then' in build_brief(ws)


def test_company_brief_leaves_examples_out_and_escapes_text():
    ws = Workspace()
    ws.set_area('Clients & Demand')
    ws.apply_notes(parse_notes('Problem: <b>Rush</b> order\nIdea: Faster delivery, cost 30, benefit 75, downside 40, 1 month'))
    text, page = build_summary(ws), build_summary_html(ws)
    assert '1 of 6 areas worked on' in text and 'Faster delivery: invest $30k, net upside $45k' in text
    for example in ('Client asks', 'Cost of client requests', 'Client agrees in writing', 'Add shift'):
        assert example not in text and example not in page
    assert '&lt;b&gt;Rush' in page and '<b>Rush' not in page
    assert '(example)' in build_brief(ws)


def test_company_brief_stays_under_three_minutes_with_every_area_full():
    ws = sample_workspace()
    for area in AREAS:
        ws.set_area(area)
        ws.confirm_examples()
        ws.set_frame(problem='Main customer wants earlier delivery dates. ' * 20,
                     objective='Keep the promised margin on every order. ' * 20)
        ws.select_option(ws.work.options[0]['id'])
        for c in ws.work.conditions:
            c.update(action='Agree revised terms in writing with the buyer. ' * 9, owner='Maria', due='15 Jan')
        ws.go_further('20 December 2026')
    minutes, fits = brief_fits(build_summary(ws))
    assert fits, minutes


# ---------- company numbers ----------
SAMPLE = ROOT / 'data' / 'example_company.xlsx'


def sample_workspace():
    ws = Workspace()
    ws.company = company.read_workbook(SAMPLE, 'Example company (made up)', sample=True)
    return ws


def excel(rows, head=company.COLUMNS):
    from openpyxl import Workbook
    book, f = Workbook(), io.BytesIO()
    for r in [head, *rows]:
        book.active.append(list(r))
    book.save(f)
    f.seek(0)
    return f


def test_example_company_adds_up_and_matches_its_own_summary_sheet():
    from openpyxl import load_workbook
    ws = sample_workspace()
    fig = ws.company_figures()
    assert fig == {'Sales': 10920, 'Cost of sales': 7753, 'Overheads': 2580, 'Cash': 640, 'Costs': 10333, 'Profit': 587}
    assert ws.company['period'] == '12 months to November 2026' and ws.company['notes'] == []
    sheet = {r[0]: r for r in load_workbook(SAMPLE, data_only=True)['Summary'].iter_rows(values_only=True)}
    for line, x in ws.company['lines'].items():
        row = sheet['Cash at the end' if line == 'Cash' else line]
        assert (row[1], row[2]) == (x['now'], x['before'])
    assert sheet['Operating profit'][1] == fig['Profit']


def test_an_idea_is_compared_with_the_company():
    ws = sample_workspace()
    ws.set_area('Clients & Demand')
    ws.apply_notes(parse_notes('Idea: Faster delivery for client A, cost 64, benefit 75, downside 40, 1 month'), drop_examples=True)
    text = ' '.join(t for t, _ in ws.sense())
    assert '10% of the cash' in text and '13% of your operating profit' in text and '$536k of cash is left' in text
    assert 'Client A is $3,200k of sales (29%), down 24%' in text
    assert not any(flag for _, flag in ws.sense())
    assert 'AGAINST COMPANY NUMBERS (Example company (made up))' in build_brief(ws)


def test_own_figures_win_and_oversized_ideas_stand_out():
    ws = sample_workspace()
    ws.set_company_own('Cash', 20)
    ws.apply_notes(parse_notes('Idea: Big bet, cost 50, benefit 900, downside 700, 6 months'), drop_examples=True)
    assert ws.company_figures()['Cash'] == 20
    assert sum(flag for _, flag in ws.sense()) == 4
    assert any('$730k short of cash' in t for t, _ in ws.sense())
    again = Workspace.from_json(ws.to_json())
    assert again.to_dict() == ws.to_dict() and again.sense() == ws.sense()
    ws.set_company_own('Cash', None)
    assert ws.company_figures()['Cash'] == 640


def test_experience_alone_is_enough_and_a_loss_gives_no_percentage():
    ws = Workspace()
    for line, x in (('Sales', 100), ('Cost of sales', 80), ('Overheads', 30)):
        ws.set_company_own(line, x)
    ws.select_option(ws.work.options[0]['id'])
    text = ' '.join(t for t, _ in ws.sense())
    assert 'operating profit is -$10k' in text and 'of your operating profit' not in text


@pytest.mark.parametrize('row, problem', [
    (('2026-13', 'Sales', 'A', 5), 'month'), (('Nov/26', 'Sales', 'A', 5), 'month'), (('2026-11', 'Tax', 'A', 5), 'Tax'),
    (('2026-11', 'Sales', 'A', '1,200'), 'not a number'), (('2026-11', 'Overheads', 'A', -5), 'positive'),
])
def test_an_unreadable_row_stops_the_import_and_is_named(row, problem):
    with pytest.raises(company.FileProblem, match='Row 3') as e:
        company.read_workbook(excel([('2026-10', 'Sales', 'A', 5), row]), 'x.xlsx')
    assert problem in str(e.value)


def test_other_files_are_refused_and_short_ones_say_so():
    with pytest.raises(company.FileProblem, match='not an Excel'):
        company.read_workbook(io.BytesIO(b'hello'), 'x.xlsx')
    with pytest.raises(company.FileProblem, match='Missing: Line'):
        company.read_workbook(excel([], head=('Month', 'Item', 'Amount ($k)')), 'x.xlsx')
    c = company.read_workbook(excel([('2026-09', 'Sales', 'A', 5), ('2026-11', 'Sales', 'A', 6)]), 'x.xlsx')
    assert c['lines']['Sales'] == {'now': 11, 'before': None}
    assert any('October 2026' in n for n in c['notes']) and any('not a full year' in n for n in c['notes'])


@pytest.mark.parametrize('cost, says', [('20-28', '$2k less than'), ('28-35', 'That fits'), ('40-60', 'at least $10k more than')])
def test_cost_items_are_checked_against_the_investment_and_the_company(cost, says):
    ws = sample_workspace()
    ws.apply_notes(parse_notes('Idea: Night shift, cost 30, benefit 75, downside 40, 1 month\n'
                               f'Cost: Extra energy | estimated | {cost}\nCost: Morale | qualitative'), drop_examples=True)
    text = ' '.join(t for t, _ in ws.cost_sense())
    assert says in text and "of your company's yearly costs ($10,333k)" in text
    assert 'Energy is $624k of cost of sales (8.0%), up 30%' in text and 'no amount yet: Morale' in text
    ws.work.costs = []
    assert ws.cost_sense() == []


def test_an_optimist_sees_what_the_benefit_would_take():
    ws = sample_workspace()
    ws.apply_notes(parse_notes('Idea: Grow client A, cost 50, benefit 950, downside 40, 6 months'), drop_examples=True)
    facts = dict(ws.sense())
    text = ' '.join(facts)
    # 950 / 29.0% gross margin = 3276 of extra sales; client A buys 3200 today
    assert '$3,276k of extra sales, 30% more than today, or 9.2% off your costs' in text
    assert 'sales went down 9.0%' in text
    assert facts['If it all comes from Client A, they would have to buy 102% more.'] is True
    ws.set_company_own('Sales', 12000)  # own figure: the file's trend no longer applies
    assert 'sales went' not in ' '.join(t for t, _ in ws.sense())
    ws.set_company_own('Sales', 5000)  # selling below cost: more sales would not help, so nothing is claimed
    assert 'extra sales' not in ' '.join(t for t, _ in ws.sense())


def test_versions_that_can_break_the_design_are_pinned():
    lines = (ROOT / 'requirements.txt').read_text().splitlines()
    for name in ('streamlit', 'starlette', 'uvicorn', 'pandas', 'altair'):
        assert any(line.startswith(f'{name}==') for line in lines), name
