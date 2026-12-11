"""Render product analytics results as a self-contained HTML dashboard."""

from __future__ import annotations

import html
import sqlite3
from pathlib import Path

from .analysis import experiment_comparison, funnel, retention


def render_dashboard(
    connection: sqlite3.Connection,
    output_path: str | Path,
    experiment_name: str,
    target_event: str,
) -> Path:
    funnel_rows = funnel(
        connection,
        ["signup", "activated", "engaged", target_event],
    )
    retention_rows = retention(connection)
    experiment = experiment_comparison(connection, experiment_name, target_event)
    target_label = html.escape(target_event.replace("_", " ").title())

    funnel_html = "".join(
        f"""
        <tr>
          <th scope="row">{html.escape(row.event_name)}</th>
          <td>{row.users:,}</td>
          <td>{row.conversion_from_start:.1%}</td>
          <td><div class="meter" role="meter" aria-label="{html.escape(row.event_name)} from signup"
            aria-valuemin="0" aria-valuemax="100" aria-valuenow="{row.conversion_from_start * 100:.1f}">
            <span style="width:{row.conversion_from_start * 100:.1f}%"></span>
          </div></td>
        </tr>"""
        for row in funnel_rows
    )
    retention_html = "".join(
        f"<tr><th scope=\"row\">{html.escape(str(row['cohort']))}</th>"
        f"<td>{int(row['cohort_size']):,}</td>"
        + "".join(
            f'<td style="--rate:{float(row[f"week_{week}"]):.3f}">'
            f'{float(row[f"week_{week}"]):.1%}</td>'
            for week in (1, 2, 4, 8)
        )
        + "</tr>"
        for row in retention_rows
    )
    lift_direction = "positive" if experiment.absolute_lift > 0 else "not positive"
    decision = (
        "Positive under the demo rule"
        if experiment.p_value < 0.05 and experiment.absolute_lift > 0
        else "Not positive under the demo rule"
    )
    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Product Growth Experiment Lab</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, sans-serif; color: #172b4d; background: #f3f6fb; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; }}
    main {{ max-width: 1120px; margin: auto; padding: 32px 20px 56px; }}
    h1 {{ margin: 0 0 8px; font-size: clamp(1.7rem, 3vw, 2.4rem); }}
    h2 {{ margin: 0 0 14px; font-size: 1.15rem; }}
    p {{ color: #52647a; line-height: 1.55; }}
    .notice {{ border-left: 4px solid #d99000; background: #fff8e6; padding: 12px 16px; border-radius: 6px; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 22px 0 16px; }}
    .card, section {{ background: white; border: 1px solid #e0e7ef; border-radius: 10px; padding: 18px; }}
    .card span {{ display: block; color: #52647a; font-size: .88rem; margin-bottom: 12px; }}
    .card strong {{ font-size: 1.45rem; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 450px), 1fr)); gap: 16px; margin-top: 16px; }}
    .scroll {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: .92rem; }}
    th, td {{ text-align: left; padding: 9px 7px; border-bottom: 1px solid #edf1f5; white-space: nowrap; }}
    th {{ color: #52647a; font-weight: 600; }}
    .meter {{ width: 150px; height: 10px; background: #e8edf5; border-radius: 99px; overflow: hidden; }}
    .meter span {{ display: block; height: 100%; background: #4169e1; border-radius: inherit; }}
    .retention td[style] {{ background: color-mix(in srgb, #55a878 calc(var(--rate) * 55%), white); }}
    .experiment {{ margin-top: 16px; }}
    .experiment p {{ margin: 8px 0; }}
    footer {{ margin-top: 20px; font-size: .88rem; color: #52647a; }}
    @media (max-width: 600px) {{ main {{ padding: 22px 12px 40px; }} .meter {{ width: 72px; }} }}
  </style>
</head>
<body>
<main>
  <header>
    <h1>Product Growth Experiment Lab</h1>
    <p>Funnel, weekly retention, and <strong>{html.escape(experiment_name)}</strong> experiment results.</p>
    <p class="notice"><strong>Synthetic demonstration data.</strong> Results are illustrative and do not describe a real product or support a real launch decision.</p>
  </header>
  <div class="cards">
    <article class="card"><span>Signup users</span><strong>{funnel_rows[0].users:,}</strong></article>
    <article class="card"><span>{target_label} conversion · control</span><strong>{experiment.control.conversion_rate:.2%}</strong></article>
    <article class="card"><span>{target_label} conversion · treatment</span><strong>{experiment.treatment.conversion_rate:.2%}</strong></article>
    <article class="card"><span>Absolute lift</span><strong>{experiment.absolute_lift:+.2%}</strong></article>
  </div>
  <div class="grid">
    <section>
      <h2>Activation funnel</h2>
      <div class="scroll"><table>
        <thead><tr><th>Step</th><th>Users</th><th>From signup</th><th>Progress</th></tr></thead>
        <tbody>{funnel_html}</tbody>
      </table></div>
    </section>
    <section>
      <h2>Weekly engaged retention</h2>
      <div class="scroll"><table class="retention">
        <thead><tr><th>Cohort</th><th>Users</th><th>Week 1</th><th>Week 2</th><th>Week 4</th><th>Week 8</th></tr></thead>
        <tbody>{retention_html}</tbody>
      </table></div>
    </section>
  </div>
  <section class="experiment">
    <h2>Experiment quality and uncertainty</h2>
    <p>Control: {experiment.control.conversions:,}/{experiment.control.users:,} converted
      ({experiment.control.conversion_rate:.2%}); treatment:
      {experiment.treatment.conversions:,}/{experiment.treatment.users:,}
      ({experiment.treatment.conversion_rate:.2%}).</p>
    <p>95% confidence interval for treatment minus control:
      [{experiment.ci_low:+.2%}, {experiment.ci_high:+.2%}];
      two-sided p-value: {experiment.p_value:.4g}.</p>
    <p>Assignment: control {experiment.srm_observed_control:.1%}, treatment
      {experiment.srm_observed_treatment:.1%}; sample-ratio check p-value:
      {experiment.srm_p_value:.4g}.</p>
    <p><strong>{decision}</strong> ({lift_direction} lift and p &lt; 0.05 rule only).
      Validate SRM, cohort maturity, guardrails, and experiment design before interpreting results.</p>
  </section>
  <footer>Retention cohorts may be immature. This static dashboard reflects the database at generation time; regenerate it after changing the data.</footer>
</main>
</body>
</html>
"""
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(document, encoding="utf-8")
    return destination
