"""Reference data: business areas and their starting figures, options, conditions and costs.

Data only - no logic, no screens. Every figure here is an illustrative starting
point that the executive overwrites with their own. Money is in $k throughout.
To add or change a business area, edit this file only.
"""

OVERVIEW = '0. Overview'
PHASES = (OVERVIEW, '1. Diagnose', '2. Explore', '3. Reality Check', '4. Costs', '5. Act')
WORK_PHASES = PHASES[1:]  # the phases that belong to one area and appear in its brief

FUNDING_MODES = (
    'Internal cash',
    'Operating budget',
    'Debt / credit line',
    'Leasing / pay-per-use',
    'Partner / supplier funded',
)

DIMENSIONS = ('Internal', 'External', 'Stakeholder')
SUPPORTED, UNRESOLVED, CHALLENGED = 'Supported', 'Unresolved', 'Challenged'
STATUSES = (SUPPORTED, UNRESOLVED, CHALLENGED)

KNOWN, ESTIMATED, QUALITATIVE = 'Known', 'Estimated', 'Qualitative'
COST_KINDS = (KNOWN, ESTIMATED, QUALITATIVE)

FAVORABLE, ADVERSE, ON_TARGET = 'Favorable', 'Adverse', 'On target'

READING_WPM = 200          # reading pace used for the 3-minute check
BRIEF_MAX_MINUTES = 3.0

SIGNAL_PROMPTS = {
    FAVORABLE: '**Favorable:** Why did this outperform? Structural and repeatable, or a one-off?',
    ADVERSE: '**Adverse:** What explains the gap, and what evidence would prove that explanation wrong?',
    ON_TARGET: '**On target:** Could the same result be reached with less cash, effort or risk?',
}


def _m(name, expected, actual, higher_is_better=True):
    return dict(name=name, expected=expected, actual=actual, higher_is_better=higher_is_better)


def _o(name, investment, benefit, downside, months, funding='Internal cash'):
    return dict(name=name, funding=funding, investment=investment, benefit=benefit,
                downside=downside, months=months)


def _c(dimension, statement, critical=False, status=UNRESOLVED):
    return dict(dimension=dimension, statement=statement, status=status, critical=critical,
                action='', owner='', due='')


def _k(name, kind, low=None, high=None):
    return dict(name=name, kind=kind, low=low, high=high if high is not None else low)


AREAS = {
    'Operations': dict(
        question='Is production delivering volume, quality and timing as planned?',
        metrics=[
            _m('Production output (units k)', 100, 92),
            _m('On-time delivery (%)', 96, 84),
            _m('Changeovers (count)', 100, 128, False),
            _m('Scrap rate (%)', 2.0, 3.1, False),
            _m('OEE (%)', 75, 68),
        ],
        options=[
            _o('Add shift', 110, 260, 70, 3, 'Operating budget'),
            _o('Improve changeovers', 65, 185, 45, 4, 'Internal cash'),
            _o('Outsource overflow', 35, 145, 85, 2, 'Operating budget'),
        ],
        conditions=[
            _c('Internal', 'Trained operators are available for the extra capacity', status=SUPPORTED),
            _c('Internal', 'Maintenance can support extended running hours'),
            _c('External', 'Key component supplier can lift volume by 15%'),
            _c('Stakeholder', 'Customer accepts the revised delivery schedule during transition', critical=True),
        ],
        costs=[
            _k('Shift premium / overtime', KNOWN, 45),
            _k('Tooling and changeover kits', ESTIMATED, 40, 60),
            _k('Disruption during transition', ESTIMATED, 10, 20),
            _k('Customer credibility', QUALITATIVE),
        ],
    ),
    # Two questions in one area: what a client's request costs, and how much of the market can be won.
    # The market figures agree: revenue / reachable market = market share, for plan and actual alike.
    'Clients & Demand': dict(
        question='What would a client request cost, and how much of the market can we win?',
        metrics=[
            _m('Cost of client requests ($k)', 30, 48, False),
            _m('Requests quoted on time (%)', 90, 72),
            _m('Reachable market ($k)', 8000, 8600),
            _m('Market share (%)', 12.5, 10.6),
            _m('Revenue ($k)', 1000, 910),
        ],
        options=[
            _o('Client asks: faster delivery', 30, 75, 40, 1, 'Operating budget'),
            _o('Client asks: design change', 50, 120, 60, 4, 'Operating budget'),
            _o('Market: new sales approach', 45, 180, 50, 6, 'Operating budget'),
            _o('Market: redesigned product', 140, 380, 130, 14, 'Internal cash'),
        ],
        conditions=[
            _c('Stakeholder', 'Client agrees in writing to pay for the change', critical=True),
            _c('Internal', 'The request does not delay other clients'),
            _c('External', 'An outside source confirms the market size'),
            _c('External', 'The current design meets what the target market wants'),
            _c('Internal', 'Growth can be funded without new borrowing'),
            _c('Internal', 'Sales has time to review the largest requests', status=SUPPORTED),
        ],
        costs=[
            _k('Faster delivery: overtime and freight', KNOWN, 30),
            _k('Design change: engineering and tooling', ESTIMATED, 40, 60),
            _k('Market: study, sales and marketing', ESTIMATED, 30, 60),
            _k('Trust of clients whose orders wait', QUALITATIVE),
        ],
    ),
    'Business Development': dict(
        question='Which growth path is worth testing, and what must be true first?',
        metrics=[
            _m('Pipeline value ($k)', 1200, 950),
            _m('Win rate (%)', 30, 24),
            _m('New-client revenue ($k)', 150, 110),
            _m('Sales cycle (days)', 90, 118, False),
        ],
        options=[
            _o('Key-account growth', 65, 230, 75, 12, 'Operating budget'),
            _o('Adjacent market pilot', 120, 360, 120, 18, 'Internal cash'),
            _o('Value-based pricing', 25, 140, 60, 6, 'Operating budget'),
        ],
        conditions=[
            _c('Stakeholder', 'Pilot customer commits to a trial order', critical=True),
            _c('Internal', 'Production has capacity for the new volume'),
            _c('Internal', 'Cash position supports longer payment terms'),
            _c('External', 'No new certification is needed to enter the market'),
        ],
        costs=[
            _k('Pilot team', KNOWN, 60),
            _k('Certification and samples', ESTIMATED, 20, 45),
            _k('Marketing', ESTIMATED, 15, 30),
            _k('Distraction from core accounts', QUALITATIVE),
        ],
    ),
    'Suppliers & Procurement': dict(
        question='Are suppliers delivering on time, on quality and on price?',
        metrics=[
            _m('Supplier on-time delivery (%)', 95, 81),
            _m('Supplier defects (ppm)', 500, 1400, False),
            _m('Purchase price index', 100, 108, False),
            _m('Inventory (days)', 45, 62, False),
        ],
        options=[
            _o('Contract renegotiation', 25, 110, 45, 4, 'Operating budget'),
            _o('Dual sourcing', 60, 130, 65, 8, 'Internal cash'),
            _o('Inventory collaboration', 35, 95, 35, 6, 'Partner / supplier funded'),
        ],
        conditions=[
            _c('External', 'Main supplier accepts service-level penalties', critical=True),
            _c('External', 'An alternative supplier can qualify within 8 weeks'),
            _c('Internal', 'Quality can audit a new supplier this quarter', status=SUPPORTED),
            _c('Internal', 'Working capital can absorb extra safety stock'),
        ],
        costs=[
            _k('Qualification and audits', KNOWN, 18),
            _k('Safety stock carrying cost', ESTIMATED, 25, 40),
            _k('Price increase exposure', ESTIMATED, 30, 90),
            _k('Supply disruption', QUALITATIVE),
        ],
    ),
    'Finance & Cash': dict(
        question='Is cash, margin and currency exposure under control?',
        metrics=[
            _m('EBITDA ($k)', 100, 90),
            _m('Operating cash flow ($k)', 120, 85),
            _m('Gross margin (%)', 32, 29),
            _m('Receivable days', 45, 58, False),
            _m('FX impact on margin (pts)', 0, -1.8),
        ],
        options=[
            _o('Partial FX forward', 28, 95, 55, 1, 'Internal cash'),
            _o('Receivables collection drive', 20, 120, 40, 3, 'Operating budget'),
            _o('Natural hedge', 20, 75, 65, 6, 'Operating budget'),
        ],
        conditions=[
            _c('External', 'Bank keeps the credit line on current terms', critical=True),
            _c('Internal', 'Treasury has liquidity for hedging margin calls', status=SUPPORTED),
            _c('Stakeholder', 'Key clients accept tighter payment terms'),
            _c('External', 'Hedging counterparty risk is acceptable'),
        ],
        costs=[
            _k('Hedging premium', KNOWN, 28),
            _k('Early-payment discounts', ESTIMATED, 10, 25),
            _k('Extra financing cost', ESTIMATED, 15, 35),
            _k('Strain on client relationships', QUALITATIVE),
        ],
    ),
    'Costs & Efficiency': dict(
        question='Where are costs rising, and which changes are worth planning?',
        metrics=[
            _m('Cost per unit ($)', 10.0, 11.2, False),
            _m('Logistics cost ($k)', 30, 48, False),
            _m('Overhead ($k)', 200, 215, False),
            _m('Energy cost ($k)', 40, 52, False),
        ],
        options=[
            _o('Freight consolidation', 15, 80, 25, 3, 'Operating budget'),
            _o('Overhead review', 30, 140, 50, 6, 'Operating budget'),
            _o('Energy efficiency upgrade', 90, 160, 30, 12, 'Leasing / pay-per-use'),
        ],
        conditions=[
            _c('Internal', 'Finance can provide costs by product line', status=SUPPORTED),
            _c('External', 'Carriers accept a consolidated schedule'),
            _c('Stakeholder', 'Employee representatives accept the overhead changes', critical=True),
            _c('Internal', 'Changes do not reduce service levels'),
        ],
        costs=[
            _k('Analysis and advice', KNOWN, 20),
            _k('One-off restructuring', ESTIMATED, 40, 90),
            _k('Morale and retention', QUALITATIVE),
        ],
    ),
}

EXAMPLE_NOTES = """Call with Operations & Commercial leads
Problem: Main customer changed a product specification mid-quarter; Line 2 stability at risk
Objective: Meet the new specification without missing the delivery schedule
Approach: Modify existing tooling and keep most of the current process
Concerns: Toolmaker lead time is tight; customer has not signed off the alternative tolerance
Metric: First-pass yield (%) | 97 | 91 | higher
Option: Modify tooling | 60 | 180 | 50 | 6 | Internal cash
Condition [External]: Toolmaker can meet a 6-week lead time
Condition [Stakeholder] (Critical): Customer accepts the alternative technical solution
Cost: Engineering hours | known | 20
Cost: Tooling modification | estimated | 40-60
Cost: Customer credibility | qualitative"""
