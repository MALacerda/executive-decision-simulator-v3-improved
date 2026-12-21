"""The executive's workspace: everything they entered, and the only place it changes.

Screens never edit data directly; they call the methods here, which check every
value. Derived figures (variances, stressed options, cost totals, condition
status) are recalculated on demand and never stored, so they cannot go stale.
Each business area keeps its own figures, options, conditions, costs and notes.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass, field

from . import company as co
from . import engine
from .catalog import (
    AREAS, COST_KINDS, DIMENSIONS, ESTIMATED, FUNDING_MODES, KNOWN, OVERVIEW, PHASES,
    QUALITATIVE, STATUSES, SUPPORTED, UNRESOLVED, WORK_PHASES,
)

SCHEMA_VERSION = 10
STRESS_LIMITS = {'benefit': (0.0, 1.5), 'downside': (0.0, 2.0)}
ROW_KINDS = ('metrics', 'options', 'conditions', 'costs')
MAX_TEXT = 2000


# ---------- value checks ----------
def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _text(x, limit=MAX_TEXT):
    return '' if x is None else str(x).strip()[:limit]


def _number(x, default=None, minimum=None):
    try:
        if x is None or x != x or str(x).strip() == '':  # None / NaN / empty cell
            return default
        v = float(str(x).replace(',', '.')) if isinstance(x, str) else float(x)
    except (TypeError, ValueError):
        return default
    return v if minimum is None else max(minimum, v)


def _choice(x, allowed, default):
    return x if x in allowed else default


def _clean_metric(d, old=None):
    old = old or {}
    name = _text(d.get('name', old.get('name')), 120)
    if not name:
        return None
    return dict(name=name,
                expected=_number(d.get('expected'), old.get('expected', 0.0)),
                actual=_number(d.get('actual'), old.get('actual', 0.0)),
                higher_is_better=bool(d.get('higher_is_better', old.get('higher_is_better', True))))


def _clean_option(d, old=None):
    old = old or {}
    name = _text(d.get('name', old.get('name')), 120)
    if not name:
        return None
    return dict(name=name,
                funding=_choice(d.get('funding', old.get('funding')), FUNDING_MODES, FUNDING_MODES[0]),
                investment=_number(d.get('investment'), old.get('investment', 0.0), 0),
                benefit=_number(d.get('benefit'), old.get('benefit', 0.0), 0),
                downside=_number(d.get('downside'), old.get('downside', 0.0), 0),
                months=int(_number(d.get('months'), old.get('months', 1), 0)))


def _clean_condition(d, old=None):
    old = old or {}
    statement = _text(d.get('statement', old.get('statement')), 300)
    if not statement:
        return None
    return dict(dimension=_choice(d.get('dimension', old.get('dimension')), DIMENSIONS, 'Internal'),
                statement=statement,
                status=_choice(d.get('status', old.get('status')), STATUSES, UNRESOLVED),
                critical=bool(d.get('critical', old.get('critical', False))),
                action=_text(d.get('action', old.get('action')), 500),
                owner=_text(d.get('owner', old.get('owner')), 80),
                due=_text(d.get('due', old.get('due')), 40))


def _clean_cost(d, old=None):
    old = old or {}
    name = _text(d.get('name', old.get('name')), 120)
    if not name:
        return None
    kind = _choice(d.get('kind', old.get('kind')), COST_KINDS, ESTIMATED)
    if kind == QUALITATIVE:
        return dict(name=name, kind=kind, low=None, high=None)
    low = _number(d.get('low'), old.get('low') or 0.0, 0)
    high = low if kind == KNOWN else _number(d.get('high'), old.get('high') or low, 0)
    return dict(name=name, kind=kind, low=min(low, high), high=max(low, high))


CLEANERS = {'metrics': _clean_metric, 'options': _clean_option,
            'conditions': _clean_condition, 'costs': _clean_cost}


@dataclass
class AreaWork:
    """Everything the executive has done inside one business area."""
    problem: str = ''
    objective: str = ''
    approach: str = ''
    concerns: list = field(default_factory=list)
    metrics: list = field(default_factory=list)
    options: list = field(default_factory=list)
    conditions: list = field(default_factory=list)
    costs: list = field(default_factory=list)
    selected_option: int | None = None     # option id
    benefit_factor: float = 1.0
    downside_factor: float = 1.0
    notes: dict = field(default_factory=dict)   # phase -> text
    visited: list = field(default_factory=list)
    next_id: int = 1
    confirmed: bool = False     # the executive said the remaining example rows are right for them
    decision: dict = field(default_factory=dict)  # {'date': text, 'state': fingerprint} once they go further

    @classmethod
    def from_catalog(cls, area):
        a = cls()
        spec = AREAS[area]
        for kind in ROW_KINDS:
            for row in copy.deepcopy(spec[kind]):
                a.add_row(kind, row)
        return a

    def add_row(self, kind, data, keep_id=False):
        row = CLEANERS[kind](data)
        if row is None:
            return None
        saved = data.get('id')
        taken = {r['id'] for k in ROW_KINDS for r in getattr(self, k)}
        if keep_id and isinstance(saved, int) and saved > 0 and saved not in taken:
            row['id'] = saved
            self.next_id = max(self.next_id, saved + 1)
        else:
            row['id'] = self.next_id
            self.next_id += 1
        getattr(self, kind).append(row)
        return row['id']


def _example_rows(area):
    """The starting rows of an area, cleaned the same way as saved ones, so they can be compared."""
    if area not in _EXAMPLES:
        _EXAMPLES[area] = {k: [CLEANERS[k](r) for r in AREAS[area][k]] for k in ROW_KINDS}
    return _EXAMPLES[area]


_EXAMPLES = {}


@dataclass
class Workspace:
    area: str = next(iter(AREAS))
    phase: str = OVERVIEW
    scratch: str = ''
    areas: dict = field(default_factory=dict)  # area name -> AreaWork
    company: dict | None = None                # consolidated from a file (see company.py)
    company_own: dict = field(default_factory=dict)  # line -> the executive's own figure

    def __post_init__(self):
        for name in AREAS:
            self.areas.setdefault(name, AreaWork.from_catalog(name))

    # ---------- navigation ----------
    @property
    def work(self) -> AreaWork:
        return self.areas[self.area]

    def set_area(self, area):
        if area in AREAS:
            self.area = area
            self._visit()

    def go_to_phase(self, phase):
        if phase in PHASES:
            self.phase = phase
            self._visit()

    def step_phase(self, step):
        self.go_to_phase(PHASES[_clamp(PHASES.index(self.phase) + step, 0, len(PHASES) - 1)])

    def open_area(self, area, phase=WORK_PHASES[0]):
        self.set_area(area)
        self.go_to_phase(phase)

    def _visit(self):
        if self.phase in WORK_PHASES and self.phase not in self.work.visited:
            self.work.visited.append(self.phase)

    # ---------- framing & notes ----------
    def set_frame(self, problem=None, objective=None, approach=None, concerns=None):
        w = self.work
        if problem is not None:
            w.problem = _text(problem)
        if objective is not None:
            w.objective = _text(objective)
        if approach is not None:
            w.approach = _text(approach)
        if concerns is not None:
            items = concerns.splitlines() if isinstance(concerns, str) else concerns
            w.concerns = [_text(c, 300) for c in items if _text(c)]

    def set_note(self, text, phase=None):
        self.work.notes[phase or self.phase] = _text(text)

    def note(self, phase=None):
        return self.work.notes.get(phase or self.phase, '')

    def set_scratch(self, text):
        self.scratch = _text(text, 20000)

    # ---------- example rows: never to be mistaken for the company's own figures ----------
    def is_example(self, kind, row, area=None):
        """True while a row is exactly as it came in the starting example. Any edit makes it the executive's."""
        area = area or self.area
        if self.areas[area].confirmed:
            return False
        return {k: v for k, v in row.items() if k != 'id'} in _example_rows(area)[kind]

    def own_rows(self, kind, area=None):
        area = area or self.area
        return [r for r in getattr(self.areas[area], kind) if not self.is_example(kind, r, area)]

    def example_count(self, area=None):
        """(rows still from the starting example, all rows)"""
        a = self.areas[area or self.area]
        total = sum(len(getattr(a, k)) for k in ROW_KINDS)
        return total - sum(len(self.own_rows(k, area)) for k in ROW_KINDS), total

    def worked_on(self, area):
        """Has the executive put anything of their own into this area?"""
        a = self.areas[area]
        return bool(a.confirmed or a.problem or a.objective or a.approach or a.concerns or a.decision
                    or any(t.strip() for t in a.notes.values()) or any(self.own_rows(k, area) for k in ROW_KINDS))

    def confirm_examples(self):
        self.work.confirmed = True

    def clear_examples(self):
        """Remove the rows that are still the starting example. The executive's own rows always stay."""
        for kind in ROW_KINDS:
            setattr(self.work, kind, self.own_rows(kind))
        self.select_option(self.work.selected_option)

    # ---------- the company's own numbers ----------
    def set_company_own(self, line, x):
        x = _number(x)
        if line in co.LINES:
            if x is None:
                self.company_own.pop(line, None)
            else:
                self.company_own[line] = x

    def company_figures(self):
        return co.figures(self.company, self.company_own)

    def has_company(self):
        return any(v is not None for v in self.company_figures().values())

    def sense_for(self, option_row):
        return co.sense_lines(option_row, self.company_figures(), (self.company or {}).get('items', ()), engine.money,
                              self._sales_moved())

    def _sales_moved(self):
        """Change in sales on the 12 months before, in %. Only when both figures come from the file."""
        line = (self.company or {}).get('lines', {}).get(co.SALES)
        if not line or not line['before'] or co.SALES in self.company_own:
            return None
        return 100 * (line['now'] / line['before'] - 1)

    def cost_sense(self, area=None):
        """The area's cost items beside the option they belong to and the company's figures."""
        rows, costs = self.option_rows(area), self.areas[area or self.area].costs
        row = self.selected_row(area) or (rows[0] if len(rows) == 1 else None)
        return co.cost_lines(costs, row, self.company_figures(), (self.company or {}).get('items', ()), engine.money)

    def sense(self, area=None):
        """The focus option (or the only one) beside the company's figures: [(text, stands out?)]"""
        rows = self.option_rows(area)
        row = self.selected_row(area) or (rows[0] if len(rows) == 1 else None)
        return self.sense_for(row) if row and self.has_company() else []

    # ---------- the executive's decision ----------
    def _state(self, area):
        a = self.areas[area]
        facts = [a.problem, a.objective, a.approach, a.concerns, a.metrics, a.options, a.conditions, a.costs,
                 a.selected_option, a.benefit_factor, a.downside_factor]
        if self.company or self.company_own:  # the decision was also taken against these
            facts.append(self.company_figures())
        return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()[:16]

    def go_further(self, date_text):
        self.work.decision = {'date': _text(date_text, 40), 'state': self._state(self.area)}

    def withdraw_decision(self):
        self.work.decision = {}

    def decision_text(self, area=None):
        """What the executive recorded, and whether the model has moved since. Empty when nothing is recorded."""
        area = area or self.area
        d = self.areas[area].decision
        if not d:
            return ''
        moved = '' if d['state'] == self._state(area) else ' The model has changed since then.'
        return f"You decided to go further on {d['date']}.{moved}"

    def open_points(self, area=None):
        """[(phase, what the model does not cover yet)]. Facts about the model, never advice on the decision."""
        area = area or self.area
        a, out = self.areas[area], []
        options, conditions = a.options, a.conditions
        examples, _ = self.example_count(area)
        if examples:
            out.append((WORK_PHASES[0], f'{examples} row{"s" if examples > 1 else ""} still from the starting example'))
        if not self.has_company():
            out.append((OVERVIEW, 'No company numbers to compare the idea with'))
        if not a.metrics:
            out.append((WORK_PHASES[0], 'No measure to tell whether it works'))
        if not options:
            out.append((WORK_PHASES[1], 'No option with figures'))
        elif len(options) > 1 and a.selected_option is None:
            out.append((WORK_PHASES[1], f'{len(options)} options and no focus chosen'))
        for o in options:
            if not o['downside']:
                out.append((WORK_PHASES[1], f"No downside estimated for {o['name']}"))
        if not conditions:
            out.append((WORK_PHASES[2], 'Nothing written down that must be true'))
        elif not any(c['critical'] for c in conditions):
            out.append((WORK_PHASES[2], 'No condition is marked critical'))
        if not a.costs:
            out.append((WORK_PHASES[3], 'No cost items'))
        idle = [c for c in conditions if c['critical'] and c['status'] != SUPPORTED and not (c['action'] and c['owner'])]
        if idle:
            out.append((WORK_PHASES[4], f'{len(idle)} open critical condition{"s" if len(idle) > 1 else ""} '
                                        'without an action and an owner'))
        return out

    # ---------- table rows (metrics, options, conditions, costs) ----------
    def rows(self, kind):
        return getattr(self.work, kind)

    def apply_table_edits(self, kind, ids, edited=None, added=None, deleted=None):
        """Apply edits from an on-screen table.

        ids: row ids in the order shown; edited: {position: {field: value}};
        added: [{field: value}]; deleted: [position].
        """
        rows = {r['id']: r for r in self.rows(kind)}
        for pos, changes in (edited or {}).items():
            pos = int(pos)
            if 0 <= pos < len(ids) and ids[pos] in rows:
                old = rows[ids[pos]]
                new = CLEANERS[kind]({**old, **changes}, old)
                if new is not None:  # an emptied name keeps the old row
                    old.update(new)
        gone = {ids[int(p)] for p in (deleted or []) if 0 <= int(p) < len(ids)}
        setattr(self.work, kind, [r for r in self.rows(kind) if r['id'] not in gone])
        added_ok = sum(1 for data in added or [] if self.work.add_row(kind, data) is not None)
        if kind == 'options' and self.work.selected_option not in {o['id'] for o in self.work.options}:
            self.work.selected_option = None
        return added_ok, len(gone)

    def set_condition_status(self, cid, status):
        for c in self.work.conditions:
            if c['id'] == cid and status in STATUSES:
                c['status'] = status

    # ---------- derived views ----------
    def metric_rows(self, area=None):
        return engine.metric_rows(self.areas[area or self.area].metrics)

    def option_rows(self, area=None):
        a = self.areas[area or self.area]
        return engine.option_rows(a.options, a.benefit_factor, a.downside_factor)

    def selected_row(self, area=None):
        a = self.areas[area or self.area]
        return next((r for r in self.option_rows(area) if r['id'] == a.selected_option), None)

    def select_option(self, option_id):
        ids = {o['id'] for o in self.work.options}
        self.work.selected_option = option_id if option_id in ids else None

    def set_stress(self, benefit=None, downside=None):
        if benefit is not None:
            self.work.benefit_factor = round(_clamp(float(benefit), *STRESS_LIMITS['benefit']), 2)
        if downside is not None:
            self.work.downside_factor = round(_clamp(float(downside), *STRESS_LIMITS['downside']), 2)

    def condition_status(self, area=None):
        return engine.condition_status(self.areas[area or self.area].conditions)

    def open_conditions(self, area=None):
        return [c for c in self.areas[area or self.area].conditions if c['status'] != SUPPORTED]

    def cost_summary(self, area=None):
        return engine.cost_summary(self.areas[area or self.area].costs)

    def overview(self):
        """One line per area: what is happening and what is still open."""
        rows = []
        for name in AREAS:
            a = self.areas[name]
            metrics = self.metric_rows(name)
            adverse = [m for m in metrics if m['signal'] == 'Adverse']
            # largest gap by size: for "lower is better" metrics an adverse gap is positive
            worst = max(adverse, key=lambda m: abs(m['variance_pct'] or 0), default=None)
            headline, _, blockers = self.condition_status(name)
            focus = self.selected_row(name)
            rows.append({
                'Area': name,
                'Own': self.worked_on(name),
                'Adverse signals': f'{len(adverse)} of {len(metrics)}',
                'Largest adverse gap': (f"{worst['name']} ({worst['variance_pct']:+.1f}%)"
                                        if worst and worst['variance_pct'] is not None
                                        else (worst['name'] if worst else '-')),
                'Conditions': headline + (f' ({len(blockers)})' if blockers else ''),
                'Open actions': sum(1 for c in self.open_conditions(name) if c['action']),
                'Focus option': focus['Option'] if focus else '-',
            })
        return rows

    # ---------- scratch pad ----------
    def apply_notes(self, parsed, drop_examples=False):
        """Build the model in the current area from what the parser read. The executive's own rows always stay.

        drop_examples: first remove the starting example, so the idea stands on its own.
        """
        if drop_examples:
            self.clear_examples()
        w = self.work
        self.set_frame(problem=parsed.get('problem'), objective=parsed.get('objective'),
                       approach=parsed.get('approach'))
        for c in parsed.get('concerns', []):
            if c not in w.concerns:
                w.concerns.append(_text(c, 300))
        keys = {'metrics': 'name', 'options': 'name', 'conditions': 'statement', 'costs': 'name'}
        added = 0
        for kind, k in keys.items():
            existing = {r[k].lower() for r in self.rows(kind)}
            for item in parsed.get(kind, []):
                if item[k].lower() not in existing and w.add_row(kind, item):
                    existing.add(item[k].lower())
                    added += 1
        return added

    # ---------- reset ----------
    def reset_area(self, area=None):
        self.areas[area or self.area] = AreaWork.from_catalog(area or self.area)
        self._visit()

    # ---------- save / load ----------
    def to_dict(self):
        return {'version': SCHEMA_VERSION, 'area': self.area, 'phase': self.phase,
                'scratch': self.scratch, 'company': self.company, 'company_own': self.company_own,
                'areas': {k: asdict(v) for k, v in self.areas.items()}}

    def to_json(self):
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_json(cls, text, into=None):
        return cls.from_dict(json.loads(text), into=into)

    @classmethod
    def from_dict(cls, raw, into=None):
        """Load a workspace file, or add a single-case file into the open area of `into`. Bad values are dropped."""
        if isinstance(raw, dict) and isinstance(raw.get('areas'), dict):
            v = raw.get('version')
            if isinstance(v, int) and v > SCHEMA_VERSION:
                raise ValueError('This file was made by a newer version of the Decision Simulator.')
            # Same or earlier version: every value is re-checked on load, so older files open
            # and anything that no longer fits is dropped rather than breaking the app.
            return cls._from_workspace(raw)
        if isinstance(raw, dict) and 'challenge' in raw and 'conditions' in raw:
            ws = into if into is not None else cls()
            ws._import_single_case(raw)
            return ws
        raise ValueError('This file is not a Decision Simulator workspace or case file.')

    @classmethod
    def _from_workspace(cls, raw):
        ws = cls()
        for name, a in (raw.get('areas') or {}).items():
            if name not in AREAS or not isinstance(a, dict):
                continue
            w = AreaWork()
            for kind in ROW_KINDS:
                for row in a.get(kind) or []:
                    if isinstance(row, dict):
                        w.add_row(kind, row, keep_id=True)
            ws.areas[name] = w
            ws.area = name
            ws.set_frame(a.get('problem', ''), a.get('objective', ''), a.get('approach', ''),
                         [c for c in a.get('concerns') or [] if isinstance(c, str)])
            ws.select_option(a.get('selected_option'))
            ws.set_stress(_number(a.get('benefit_factor'), 1.0), _number(a.get('downside_factor'), 1.0))
            for phase, text in (a.get('notes') or {}).items():
                if phase in WORK_PHASES:
                    ws.set_note(text, phase)
            w.visited = [p for p in WORK_PHASES if p in (a.get('visited') or [])]
            w.confirmed = a.get('confirmed') is True
            d = a.get('decision')
            if isinstance(d, dict) and d.get('date') and d.get('state'):
                w.decision = {'date': _text(d['date'], 40), 'state': _text(d['state'], 16)}
        ws.area = raw.get('area') if raw.get('area') in AREAS else next(iter(AREAS))
        ws.set_scratch(raw.get('scratch', ''))
        ws.company = co.clean(raw.get('company'))
        for line, x in (raw.get('company_own') or {}).items():
            ws.set_company_own(line, x)
        ws.go_to_phase(raw.get('phase') if raw.get('phase') in PHASES else OVERVIEW)
        return ws

    def _import_single_case(self, raw):
        """A single-case file holds one case; it lands in the open area, added to what is there."""
        self.set_frame(raw.get('challenge'), raw.get('objective'), raw.get('approach'))
        for c in raw.get('concerns') or []:
            if isinstance(c, str) and c not in self.work.concerns:
                self.work.concerns.append(_text(c, 300))
        for c in raw.get('costs') or []:
            if isinstance(c, dict):
                self.work.add_row('costs', {**c, 'low': (c.get('low') or 0) / 1000 if c.get('low') is not None else None,
                                            'high': (c.get('high') or 0) / 1000 if c.get('high') is not None else None})
        for c in raw.get('conditions') or []:
            if isinstance(c, dict):
                self.work.add_row('conditions', {**c, 'action': c.get('mitigation_action', '')})
        for name in raw.get('selected_alternatives') or []:
            if isinstance(name, str) and name not in {o['name'] for o in self.work.options}:
                self.work.add_row('options', dict(name=name, investment=0, benefit=0, downside=0, months=1))
        if raw.get('scratchpad_notes') and not self.scratch:
            self.set_scratch(raw['scratchpad_notes'])
