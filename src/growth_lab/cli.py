"""Command-line interface for growth analysis."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .analysis import connect, experiment_comparison, funnel, retention
from .dashboard import render_dashboard


ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="growth-lab",
        description="Analyze product funnels, retention, and A/B experiments.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    generate = subcommands.add_parser("generate", help="Generate a reproducible demo dataset")
    generate.add_argument("--users", type=int, default=5000)
    generate.add_argument("--days", type=int, default=90)
    generate.add_argument("--seed", type=int, default=42)

    subcommands.add_parser("analyze", help="Run all analyses")

    funnel_parser = subcommands.add_parser("funnel", help="Run the activation funnel")
    funnel_parser.add_argument(
        "--steps",
        nargs="+",
        default=["signup", "activated", "engaged", "purchased"],
    )

    subcommands.add_parser("retention", help="Show weekly retention cohorts")

    experiment = subcommands.add_parser("experiment", help="Evaluate the demo experiment")
    experiment.add_argument("--name", default="checkout_redesign")
    experiment.add_argument("--target", default="purchased")

    dashboard = subcommands.add_parser("dashboard", help="Generate the HTML dashboard")
    dashboard.add_argument("--name", default="checkout_redesign")
    dashboard.add_argument("--target", default="purchased")
    dashboard.add_argument(
        "--output",
        type=Path,
        default=Path("reports/dashboard.html"),
    )
    return parser


def print_funnel(connection) -> None:
    print("FUNNEL")
    print("step | users | from_start | from_previous")
    for step in funnel(connection, ["signup", "activated", "engaged", "purchased"]):
        print(
            f"{step.event_name} | {step.users} | "
            f"{step.conversion_from_start:.1%} | "
            f"{step.conversion_from_previous:.1%}"
        )


def print_retention(connection) -> None:
    print("\nRETENTION")
    print("cohort | size | week 1 | week 2 | week 4 | week 8")
    for row in retention(connection):
        print(
            f"{row['cohort']} | {row['cohort_size']} | "
            f"{row['week_1']:.1%} | {row['week_2']:.1%} | "
            f"{row['week_4']:.1%} | {row['week_8']:.1%}"
        )


def print_experiment(connection, name: str, target: str) -> None:
    result = experiment_comparison(connection, name, target)
    print("\nEXPERIMENT")
    print(
        f"control: {result.control.conversions}/{result.control.users} "
        f"({result.control.conversion_rate:.2%})"
    )
    print(
        f"treatment: {result.treatment.conversions}/{result.treatment.users} "
        f"({result.treatment.conversion_rate:.2%})"
    )
    print(f"absolute lift: {result.absolute_lift:+.2%}")
    print(f"relative lift: {result.relative_lift:+.1%}")
    print(f"95% CI: [{result.ci_low:+.2%}, {result.ci_high:+.2%}]")
    print(f"two-sided p-value: {result.p_value:.4g}")
    print(
        "SRM: "
        f"control {result.srm_observed_control:.1%}, "
        f"treatment {result.srm_observed_treatment:.1%}, "
        f"p={result.srm_p_value:.4g}"
    )
    print("decision: " + (
        "SHIP" if result.p_value < 0.05 and result.absolute_lift > 0
        else "DO NOT SHIP"
    ))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    data_dir = ROOT / "data"
    database = data_dir / "growth.db"

    if args.command == "generate":
        script = ROOT / "scripts" / "generate_data.py"
        return subprocess.call(
            [sys.executable, str(script), "--users", str(args.users),
             "--days", str(args.days), "--seed", str(args.seed)]
        )

    if not database.exists():
        print("Database not found. Run: growth-lab generate", file=sys.stderr)
        return 2

    with connect(database) as connection:
        if args.command in ("analyze", "funnel"):
            if args.command == "funnel":
                print("FUNNEL")
                print("step | users | from_start | from_previous")
                for step in funnel(connection, args.steps):
                    print(
                        f"{step.event_name} | {step.users} | "
                        f"{step.conversion_from_start:.1%} | "
                        f"{step.conversion_from_previous:.1%}"
                    )
            else:
                print_funnel(connection)
        if args.command in ("analyze", "retention"):
            print_retention(connection)
        if args.command in ("analyze", "experiment"):
            if args.command == "experiment":
                print_experiment(connection, args.name, args.target)
            else:
                print_experiment(connection, "checkout_redesign", "purchased")
        if args.command == "dashboard":
            output = render_dashboard(
                connection,
                args.output,
                args.name,
                args.target,
            )
            print(f"Dashboard: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
