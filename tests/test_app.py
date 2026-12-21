"""Clicks through the real app headlessly: run with  python -m pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from simulator.catalog import AREAS, PHASES

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


@pytest.fixture(autouse=True)
def private_autosave(tmp_path, monkeypatch):
    monkeypatch.setenv('DECISION_SIM_HOME', str(tmp_path))  # never touch the real autosave


def start():
    return ok(AppTest.from_file(APP, default_timeout=30).run())


def ok(at):
    assert not at.exception, at.exception
    return at


def button(at, label, where=None):
    return next(b for b in (where or at).button if b.label.startswith(label))


def test_every_area_and_phase_renders():
    at = start()
    for area in AREAS:
        ok(at.sidebar.selectbox[0].select(area).run())
        for _ in PHASES[1:]:
            ok(button(at, 'Next').click().run())
        assert at.session_state.ws.phase == PHASES[-1]
        for _ in PHASES[1:]:
            ok(button(at, 'Previous').click().run())


def test_walkthrough_notes_to_brief_and_autosave():
    at = start()
    ws = lambda: at.session_state.ws
    ok(at.button(key='open|Suppliers & Procurement').click().run())
    assert ws().area == 'Suppliers & Procurement' and ws().phase == PHASES[1]

    ok(button(at, 'Scratch pad').click().run())
    ok(button(at, 'Load example').click().run())
    ok(button(at, 'Build a model').click().run())
    ok(button(at, 'Build the model').click().run())
    assert ws().work.problem.startswith('Main customer')

    assert ws().phase == PHASES[2]  # an idea with figures opens in Explore
    assert ws().example_count()[0] == 0  # the starting example made room for the idea
    ws().apply_table_edits('options', [], added=[{'name': 'Second option', 'investment': 10, 'benefit': 20}])
    ok(at.run())
    names = [o['name'] for o in ws().work.options]
    focus = next(s for s in at.selectbox if s.label.startswith('Focus'))
    ok(focus.select(ws().work.options[1]['id']).run())
    assert ws().selected_row()['Option'] == names[1]
    ok(at.slider[0].set_value(60).run())
    assert ws().work.benefit_factor == 0.6

    ok(at.text_area(key=f'note|{ws().area}|{PHASES[2]}').input('Dual sourcing holds at 60%').run())

    # A new session (closed tab, power cut) reopens the same work from the autosave
    again = start()
    assert again.session_state.ws.to_dict() == ws().to_dict()


def test_reset_area_restores_the_example():
    at = start()
    ws = lambda: at.session_state.ws
    ok(at.button(key='open|Operations').click().run())
    ok(button(at, 'Scratch pad').click().run())
    ok(button(at, 'Load example').click().run())
    ok(button(at, 'Build a model').click().run())
    ok(button(at, 'Build the model').click().run())
    ok(button(at, 'Reset Operations', where=at.sidebar).click().run())
    assert ws().work.problem == '' and len(ws().work.conditions) == len(AREAS['Operations']['conditions'])


def test_brief_opens_with_typeset_view_and_downloads():
    at = start()
    ok(at.button(key='open|Finance & Cash').click().run())
    ok(button(at, 'Open the brief').click().run())
    assert any('Blocked by' in h.proto.body for h in at.get('html'))


def test_online_demo_never_reads_or_writes_the_shared_autosave(monkeypatch, tmp_path):
    from simulator import Workspace, storage
    planted = Workspace()
    planted.set_frame(problem='Another visitor’s plan')
    storage.save(planted)
    before = storage.autosave_path().read_text(encoding='utf-8')
    monkeypatch.setenv('DECISION_SIM_AUTOSAVE', '0')
    at = start()
    assert at.session_state.ws.work.problem == ''
    ok(at.button(key='open|Operations').click().run())
    assert storage.autosave_path().read_text(encoding='utf-8') == before
    assert any('Online demo' in m.value for m in at.sidebar.markdown)


def saved_copies(tmp_path):
    return [p.read_text(encoding='utf-8') for p in sorted(tmp_path.glob('autosave-before-*.json'))]


def test_start_fresh_twice_still_keeps_the_work(tmp_path):
    at = start()
    ok(at.button(key='open|Operations').click().run())
    ok(at.text_area(key='frame|problem|Operations').input('Months of work').run())
    for _ in range(2):
        ok(button(at, 'Start fresh', where=at.sidebar).click().run())
    copies = saved_copies(tmp_path)
    assert at.session_state.ws.work.problem == '' and len(copies) == 1 and 'Months of work' in copies[0]


def test_importing_a_file_keeps_the_work_it_replaces(tmp_path):
    from simulator import Workspace
    incoming = Workspace()
    incoming.set_frame(problem='From the other laptop')
    at = start()
    ok(at.button(key='open|Operations').click().run())
    ok(at.text_area(key='frame|problem|Operations').input('Months of work').run())
    ok(at.sidebar.file_uploader[0].upload('w.json', b'{"not": "ours"}', 'application/json').run())
    ok(button(at, 'Load this file').click().run())
    assert at.session_state.ws.work.problem == 'Months of work' and saved_copies(tmp_path) == []
    ok(at.sidebar.file_uploader[0].upload('w.json', incoming.to_json().encode(), 'application/json').run())
    ok(button(at, 'Load this file').click().run())
    assert at.session_state.ws.work.problem == 'From the other laptop'
    assert len(saved_copies(tmp_path)) == 1 and 'Months of work' in saved_copies(tmp_path)[0]


def test_nothing_is_reset_when_the_safety_copy_fails(monkeypatch):
    from simulator import storage
    at = start()
    ok(at.button(key='open|Operations').click().run())
    ok(at.text_area(key='frame|problem|Operations').input('Months of work').run())

    def full_disk(*_):
        raise OSError('disk full')
    monkeypatch.setattr(storage, 'keep_copy', full_disk)
    ok(button(at, 'Start fresh', where=at.sidebar).click().run())
    assert at.session_state.ws.work.problem == 'Months of work'


def test_unclear_figures_are_named_on_screen():
    at = start()
    ok(at.button(key='open|Operations').click().run())
    ok(button(at, 'Scratch pad').click().run())
    ok(at.text_area(key='scratch').input('Option: New plant | 1,200 | 2,500 | 300 | 6').run())
    ok(button(at, 'Build a model').click().run())
    assert any('1,200 | 2,500' in w.value for w in at.warning)


def test_losses_are_labelled_as_losses_and_never_share_a_row_with_the_downside():
    from simulator.engine import option_rows
    from ui.charts import option_records
    option = dict(id=1, name='Add shift', funding='Internal cash', investment=110, benefit=260, downside=70, months=3)
    net, risk = option_records(option_rows([option], benefit_factor=0.3))
    assert (net['Measure'], net['Value'], net['Label']) == ('Net loss', -32, '-$32k')
    assert net['Row'] != risk['Row'] and risk['Label'] == '$70k'
    assert option_records(option_rows([option]))[0]['Measure'] == 'Net upside'


def test_scratch_pad_opens_and_closes_without_losing_notes():
    at = start()
    ok(at.button(key='open|Operations').click().run())
    assert not [t for t in at.text_area if t.label == 'Scratch pad']
    ok(at.button(key='pad_toggle').click().run())
    ok(at.text_area(key='scratch').input('Half an idea').run())
    ok(at.button(key='pad_toggle').click().run())
    ok(button(at, 'Next').click().run())
    ok(at.button(key='pad_toggle').click().run())
    assert at.text_area(key='scratch').value == 'Half an idea'


def test_the_last_step_ends_in_the_brief():
    at = start()
    for _ in PHASES[1:]:
        assert not [b for b in at.button if b.key == 'brief_footer']
        ok(button(at, 'Next').click().run())
    assert at.button(key='brief_footer') and not [b for b in at.button if b.label == 'Next']


def test_overview_does_not_show_the_question_of_a_single_area():
    question = AREAS['Operations']['question']
    at = start()
    assert not any(question in m.value for m in at.sidebar.markdown)
    ok(at.button(key='open|Operations').click().run())
    assert any(question in m.value for m in at.sidebar.markdown)


def test_an_idea_goes_from_scratch_pad_to_model_to_decision_to_reset():
    at = start()
    ws = lambda: at.session_state.ws
    notes = ('Talked to client A\nIdea: Faster delivery for client A, cost 30, benefit 75, downside 40, 1 month\n'
             'Must be true (critical): Client A pays for it')
    ok(at.text_area(key='scratch').input(notes).run())
    ok(button(at, 'Build a model').click().run())
    assert any('pays back if 40% of the benefit arrives' in m.value for m in at.markdown)
    ok(at.selectbox(key='pad_area').select('Clients & Demand').run())
    ok(button(at, 'Build the model').click().run())
    assert ws().area == 'Clients & Demand' and ws().phase == PHASES[2]
    assert [o['name'] for o in ws().work.options] == ['Faster delivery for client A']  # examples are gone
    assert [c['critical'] for c in ws().work.conditions] == [True] and ws().work.costs == []
    for _ in range(3):
        ok(button(at, 'Next').click().run())
    assert any('No cost items' in m.value for m in at.markdown)
    ok(button(at, 'Go further').click().run())
    assert ws().decision_text().startswith('You decided to go further on')
    ok(at.button(key='reset_idea').click().run())
    assert ws().decision_text() == '' and len(ws().work.options) == 4 and ws().scratch == notes


def test_example_notice_and_company_brief():
    at = start()
    ok(button(at, 'Open the company brief').click().run())
    assert any('Nothing here is yours yet' in i.value for i in at.info)
    ok(at.button(key='open|Finance & Cash').click().run())
    ok(at.button(key='ex_keep').click().run())
    assert not [b for b in at.button if b.key == 'ex_keep']
    ok(button(at, 'Previous').click().run())
    ok(button(at, 'Open the company brief').click().run())
    page = ' '.join(h.proto.body for h in at.get('html'))
    assert 'Finance &amp; Cash' in page and '1 of 6 areas worked on' in page


def test_company_numbers_from_example_file_and_experience_reach_the_idea():
    at = start()
    ws = lambda: at.session_state.ws
    ok(button(at, 'Use the example company').click().run())
    assert ws().company_figures()['Sales'] == 10920
    ok(at.text_area(key='scratch').input('Idea: Rush order for client A, cost 30, benefit 75, downside 40, 1 month').run())
    ok(button(at, 'Build a model').click().run())
    assert any('of the cash you have' in m.value and 'Client A is' in m.value for m in at.markdown)
    ok(button(at, 'Build the model').click().run())
    assert any('Does it make sense with your numbers?' in m.value for m in at.markdown)


def test_own_file_is_shown_before_it_is_used_and_a_bad_one_changes_nothing():
    data = (Path(APP).parent / 'data' / 'example_company.xlsx').read_bytes()
    mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    at = start()
    box = lambda: next(f for f in at.file_uploader if f.label.startswith('Or upload'))
    ok(box().upload('bad.xlsx', b'nope', mime).run())
    assert any('Nothing was changed' in e.value for e in at.error)
    ok(box().upload('mine.xlsx', data, mime).run())
    assert at.session_state.ws.company is None
    ok(button(at, 'Use these numbers').click().run())
    assert at.session_state.ws.company['source'] == 'mine.xlsx'


def test_figures_from_experience_replace_the_file_and_can_be_emptied():
    at = start()
    ws = lambda: at.session_state.ws
    ok(at.number_input(key='company_own_Sales').set_value(5000).run())
    assert ws().company_figures()['Sales'] == 5000  # no file needed
    ok(button(at, 'Use the example company').click().run())
    assert ws().company_figures()['Sales'] == 5000 and ws().company_figures()['Costs'] == 10333
    ok(at.number_input(key='company_own_Sales').set_value(None).run())
    assert ws().company_figures()['Sales'] == 10920


def test_a_refresh_does_not_disturb_boxes_or_fold_the_section_being_typed_in():
    at = start()
    ok(at.button(key='open|Operations').click().run())
    section_open = lambda: at.session_state['frame_open|Operations']
    assert section_open()
    ok(at.text_area(key='frame|problem|Operations').input('Freight is up').run())
    assert section_open()
    # a value pushed again on refresh would overwrite what is being typed in the next box
    assert not at.text_area(key='frame|objective|Operations').proto.set_value
