"""Load a comparison and render a self-contained HTML report."""

from base64 import b64encode
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from pathlib import Path

from .inputs import read_inventory, read_snapshot
from .model import BLOCKING, Change, Inventory, compare


@dataclass(frozen=True)
class Comparison:
    baseline: Inventory
    current: Inventory
    changes: list[Change]
    sources: set[Path]


def load_comparison(config: Path, baseline: Path, report_root: Path | None) -> Comparison:
    current, sources = read_inventory(config, report_root)
    baseline = baseline.resolve(strict=True)
    expected = read_snapshot(baseline)
    return Comparison(expected, current, compare(expected, current), sources | {baseline})


STYLE = """
:root {
  color-scheme: light dark;
  --page: #f2f5f9;
  --surface: #fff;
  --ink: #19243b;
  --muted: #4c5b72;
  --line: #d7e0ea;
  --brand: #184686;
  --warning: #872c22;
  --good: #16634b;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #101724;
    --surface: #182334;
    --ink: #eaf0fa;
    --muted: #b5c2d8;
    --line: #3a4860;
    --brand: #a5c8ff;
    --warning: #ffb1a4;
    --good: #9fdec6;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink); font: 1rem/1.58 system-ui, sans-serif; }
main { max-width: 72rem; margin: auto; padding: clamp(1rem, 4vw, 3rem); }
header { border-top: .32rem solid var(--brand); padding-top: 1.3rem; margin-bottom: 1.6rem; }
h1, h2, p { margin: 0; }
h1 { font-size: clamp(2rem, 5vw, 3.5rem); line-height: 1.16; overflow-wrap: anywhere; }
h2 { font-size: 1.28rem; margin-bottom: .6rem; }
header p, .hint, .filters p { color: var(--muted); }
header p { margin-top: .6rem; }
.status { font-weight: 700; }
.warning { color: var(--warning); }
.clean { color: var(--good); }
section { background: var(--surface); border: 1px solid var(--line); border-radius: .85rem; padding: clamp(.8rem, 2.6vw, 1.5rem); margin-top: 1.1rem; }
.hint { margin-bottom: .9rem; font-size: .93rem; }
.table { overflow: auto; }
table { border-collapse: collapse; width: 100%; text-align: left; }
th, td { padding: .65rem .75rem; border-bottom: 1px solid var(--line); vertical-align: top; }
tr:last-child td { border-bottom: 0; }
th { color: var(--muted); font-size: .86rem; }
.numeric { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
code { font-family: ui-monospace, Consolas, monospace; font-size: .87rem; overflow-wrap: anywhere; }
.filters { display: flex; gap: .75rem; align-items: end; flex-wrap: wrap; margin: .9rem 0; }
.filters[hidden], tr[hidden] { display: none; }
label { display: grid; gap: .25rem; font-weight: 650; font-size: .85rem; }
input, select { font: inherit; color: inherit; background: var(--surface); border: 1px solid var(--line); border-radius: .3rem; padding: .45rem .65rem; max-width: 100%; }
:focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }
"""

FILTER = """
const filters = document.querySelector(".filters");
const search = document.getElementById("test-search");
const environment = document.getElementById("environment-filter");
const kind = document.getElementById("change-filter");
const rows = Array.from(document.querySelectorAll("#changes tbody tr"));
function showMatches() {
  const query = search.value.trim().toLowerCase();
  let count = 0;
  for (const row of rows) {
    const matches =
      (!environment.value || row.dataset.environment === environment.value) &&
      (!kind.value || row.dataset.kind === kind.value) &&
      row.textContent.toLowerCase().includes(query);
    row.hidden = !matches;
    count += Number(matches);
  }
  document.getElementById("match-count").textContent = count + " of " + rows.length + " shown";
}
filters.addEventListener("input", showMatches);
filters.hidden = false;
showMatches();
"""

CHANGE_NAMES = {
    "missing": "Missing",
    "newly_skipped": "Newly skipped",
    "added": "Added",
    "resumed": "Resumed",
}


def render_html(comparison: Comparison) -> str:
    blocking = Counter(
        change.environment for change in comparison.changes if change.kind in BLOCKING
    )
    blocked = sum(blocking.values())
    total = len(comparison.changes)
    if blocked:
        verdict = f"{blocked} blocking change" + ("" if blocked == 1 else "s")
        status_class = "warning"
    else:
        verdict = "No missing or newly skipped tests"
        status_class = "clean"

    environments = []
    for environment, cases in sorted(comparison.current.items()):
        skipped = sum(cases.values())
        cells = [len(comparison.baseline[environment]), len(cases) - skipped,
                 skipped, blocking[environment]]
        numeric = "".join(f'<td class="numeric">{value}</td>' for value in cells)
        environments.append(f"<tr><td><code>{escape(environment)}</code></td>{numeric}</tr>")

    changes = []
    for change in comparison.changes:
        environment = escape(change.environment)
        label = escape(change.case.label())
        friendly_kind = CHANGE_NAMES[change.kind]
        change_class = "warning" if change.kind in BLOCKING else ""
        elsewhere = ", ".join(f"<code>{escape(name)}</code>" for name in change.executed_elsewhere)
        changes.append(
            f'<tr data-kind="{change.kind}" data-environment="{environment}">'
            f'<td class="{change_class}">{friendly_kind}</td><td><code>{environment}</code></td>'
            f'<td><code>{label}</code></td><td>{elsewhere or "—"}</td></tr>'
        )

    detail = '<p class="hint">Every test identity matched the baseline.</p>'
    script = ""
    if changes:
        environment_options = "".join(
            f'<option value="{escape(name)}">{escape(name)}</option>'
            for name in sorted(comparison.current)
        )
        kind_options = "".join(
            f'<option value="{kind}">{friendly}</option>' for kind, friendly in CHANGE_NAMES.items()
        )
        detail = f"""
        <div class="filters" hidden>
          <label>Search changes <input id="test-search" type="search"></label>
          <label>Environment <select id="environment-filter"><option value="">All environments</option>{environment_options}</select></label>
          <label>Change <select id="change-filter"><option value="">All changes</option>{kind_options}</select></label>
          <p id="match-count" role="status"></p>
        </div>
        <div class="table"><table id="changes">
          <thead><tr><th scope="col">Change</th><th scope="col">Environment</th>
          <th scope="col">Test</th><th scope="col">Executed elsewhere</th></tr></thead>
          <tbody>{"".join(changes)}</tbody>
        </table></div>"""
        script = f"<script>{FILTER}</script>"

    digest = b64encode(sha256(FILTER.encode("utf-8")).digest()).decode("ascii")
    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
  <title>SuiteLedger test execution report</title>
  <style>{STYLE}</style>
</head>
<body>
  <main>
    <header>
      <h1>SuiteLedger test execution report</h1>
      <p><span class="status {status_class}">{verdict}</span> · {total} total change{"s" if total != 1 else ""}</p>
    </header>
    <section aria-labelledby="environments">
      <h2 id="environments">Environment coverage</h2>
      <p class="hint">Counts are test identities. Executed includes tests that ran and failed.</p>
      <div class="table"><table>
        <thead><tr><th scope="col">Environment</th><th scope="col" class="numeric">Baseline tests</th>
        <th scope="col" class="numeric">Executed</th><th scope="col" class="numeric">Skipped</th>
        <th scope="col" class="numeric">Blocking changes</th></tr></thead>
        <tbody>{"".join(environments)}</tbody>
      </table></div>
    </section>
    <section aria-labelledby="test-changes">
      <h2 id="test-changes">Test changes</h2>
      {detail}
    </section>
  </main>
  {script}
</body>
</html>
"""
    # Keep stdout redirection portable on terminals that use legacy encodings.
    return document.encode("ascii", "xmlcharrefreplace").decode("ascii")
