# Executive Decision Simulator

Version 3.0

A simple, deterministic tool for CEOs and directors to see what is happening in the business,
understand why results did or did not materialize, test alternatives, reality-check them with
clients, suppliers, banks, staff, understand the costs, and plan the changes, all in a
brief designed to be read in about 3 minutes. The app warns you when it runs longer.

Every screen opens with one sentence that states the situation in figures, and the brief is a
typeset document of one or two pages you can print or save as PDF.

**It never decides.** It measures, compares and shows what is still open. The brief says
"Blocked by: customer approval", never "go" or "no-go".

## Start it

**Windows:** double-click `Start Simulator (Windows).bat`.
**Mac:** double-click `Start Simulator (Mac).command`. The first time, right-click and choose Open.
If the Mac says it cannot open it (this can happen after downloading from GitHub), open Terminal in
the folder and run `bash "Start Simulator (Mac).command"` once.

The first start installs what it needs (internet needed once, about a minute). After that it works
with no internet: office, plane, hotel. If that first setup is interrupted, just start it again. It needs Python 3.11 or newer ([python.org](https://www.python.org/downloads/)).

From a terminal instead: `pip install -r requirements.txt`, then
`streamlit run app.py --server.address localhost` (keep `--server.address localhost` so only this computer can reach it).

## Your work is saved automatically

Every change is saved on this computer as soon as you leave the box or cell you are typing in, so a closed
tab, a flat battery or a power cut loses at most what you were typing at that moment. Opening the app again brings you back where you were.

- Windows: `C:\Users\<you>\.decision_simulator\autosave.json`
- Mac: `/Users/<you>/.decision_simulator/autosave.json`

**Export workspace** saves a copy you can keep or move to another laptop. **Import** loads it back.
A single-case file from the earlier prototype can also be imported: it is added to the area that is open.
**Import**, **Reset** and **Start fresh** first keep the previous work beside the autosave, as
`autosave-before-import-<date>-<time>.json`, `autosave-before-reset-…` or `autosave-before-clearing-…`. Each copy has its
own name, so none is overwritten. To go back, import that file. (The online demo keeps no copies.)

Open the app in one browser tab at a time: two tabs share the same autosave, and the last change wins.

**Confidentiality:** started with the scripts above, the app only answers on this computer
(`localhost`). Others on hotel or office Wi-Fi cannot reach it, and your work is not sent online.
Don't put real company figures on a public website or in a public GitHub repository.

## Online demo (Streamlit Community Cloud)

The same files run on [Streamlit Community Cloud](https://share.streamlit.io): push this folder to
GitHub, then create an app with `app.py` as the main file. Online, the app behaves differently on purpose:

- **No autosave.** Work stays in the visitor's browser tab only and is gone when the tab closes.
  Visitors never see each other's work. Use **Export workspace** to keep a copy.
- The sidebar says it is an online demo. Use the example figures there, not real company data.

To force autosave on or off anywhere, set the environment variable `DECISION_SIM_AUTOSAVE` to `1` or `0`.

## How it works

Six business areas, each with its own figures, options, conditions, costs and notes:
Operations · Clients & Demand · Business Development · Suppliers & Procurement · Finance & Cash ·
Costs & Efficiency. The starting figures are examples: overwrite them with yours.

| Phase | Question |
|---|---|
| 0. Overview | What is happening across the business, and where is something blocked? |
| 1. Diagnose | Plan vs actual: what is off, and why? |
| 2. Explore | Which options are worth testing? What if benefits fall short? (stress test) |
| 3. Reality Check | What must be true, inside, outside and with stakeholders? Which are critical? |
| 4. Costs | What will it cost: known, estimated range, or not yet quantified? |
| 5. Act | For each open condition: the action, owner and date |

**The brief:** "Open the brief" shows it as a document. "Download to print or save as PDF" gives a
single HTML file with its fonts inside; open it in any browser and choose Print, then Save as PDF. A short
brief fits one A4 page; a fully completed one can run to two. A plain-text version is there for email.

**Scratch pad: from an idea to a decision.** It is on the Overview, and beside the steps at the press of a button.

1. Write the idea and its numbers (in $k): `Idea: Faster delivery for client A, cost 30, benefit 75, downside 40, 1 month`,
   and what it depends on: `Must be true (critical): Client A pays for it`. Anything else stays as free notes. Benefit means
   extra profit or savings, not extra sales.
2. "Build a model from my notes…" shows what it understood, with a first test of the numbers. Nothing is built until
   you confirm. By default the starting example is removed first, so the idea stands on its own. Your own rows always stay.
3. Look deeper (Explore), check it against reality (Reality Check), cost it (Costs).
4. Act lists what the model does not cover yet. Then you go further, which is recorded with the date, or reset.
   Resetting keeps your notes, and a safety copy of the model.

It reads fixed patterns, with no AI, and never guesses: a line with a missing or unclear figure is listed for you to
check. All formats are under "Note formats the reader understands". Use a dot or a comma for decimals, and no
thousands separators: `1200`, not `1,200`. Months must be whole numbers.

**Company numbers** (Overview): sales, cost of sales, overheads and cash. "Use the example company" loads two years of
made-up monthly figures from `data/example_company.xlsx`; the same file is the template for your own. The app adds up
the last 12 months. Under "My figures" the executive can replace any line with a figure from experience, with or without
a file. In Costs, the cost items are compared with the investment assumed for
the option and with the company's yearly costs. Each option is then compared with them: investment against cash, benefit against sales and operating profit,
downside against profit, what the benefit would take in extra sales (at the company's gross margin) or in lower costs,
and the cash left if both the investment and the downside are lost. If an idea names something
in the file, such as "Client A", its figures are shown too. These are sizes, not a verdict.

**Example figures** are marked "Example" until you change them, remove them or confirm they are right for you.
The area brief marks them too.

**The company brief** (Overview) sums up only the areas you worked on, in under 3 minutes, and leaves untouched
examples out.

## For whoever maintains it

## Known limitations

- **Not yet tested with executives.** The automated tests check that the calculations and screens
  work as intended. They do not show that the method leads to better decisions.
- **"Widest gap" compares percentages.** A measure with a plan of zero has no percentage, so it ranks
  last however large its gap is. In the Finance example this affects "FX impact on margin". The measure
  still appears in the table and the brief, marked Adverse.
- **Reading time is an estimate**, based on 200 words a minute. Long notes can take a brief past
  3 minutes.

| File | Holds | Change it when… |
|---|---|---|
| `simulator/catalog.py` | Areas, starting figures, options, conditions, costs, wording of prompts | adding or editing an area |
| `simulator/engine.py` | Calculations and the notes reader | a formula or note format changes |
| `simulator/workspace.py` | The executive's work and every allowed change to it; save/load; single-case import | something new must be remembered |
| `simulator/company.py` | Reading the Excel file, and the comparison with company numbers | a line or a comparison changes |
| `simulator/storage.py` | Autosave on this computer (off when hosted online; see `ui/state.py`) | the save location changes |
| `simulator/brief.py` | The 3-minute briefs: one area, and the company | its wording or layout changes |
| `ui/` | One file per part of the screen | that part of the screen changes |
| `ui/style.py` + `.streamlit/config.toml` | Colours, type, the stylesheet | the look changes (keep the two in step) |
| `ui/charts.py` | The gap and upside/downside charts | a chart changes |
| `static/fonts/` | IBM Plex Sans and Serif (SIL Open Font License), so it looks the same offline | rarely |
| `app.py` | Page layout only | the layout changes |

`simulator/` has no screen code, so the logic is tested on its own. Run `python -m pytest`
(`pip install pytest` first). The tests never touch your real autosave.
