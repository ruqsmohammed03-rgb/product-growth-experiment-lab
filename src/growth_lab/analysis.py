"""Core funnel, retention, and experiment calculations."""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class FunnelStep:
    event_name: str
    users: int
    conversion_from_start: float
    conversion_from_previous: float


@dataclass(frozen=True)
class ExperimentResult:
    variant: str
    users: int
    conversions: int
    conversion_rate: float


@dataclass(frozen=True)
class ExperimentComparison:
    control: ExperimentResult
    treatment: ExperimentResult
    absolute_lift: float
    relative_lift: float
    z_score: float
    p_value: float
    ci_low: float
    ci_high: float
    srm_observed_control: float
    srm_observed_treatment: float
    srm_p_value: float


def connect(database: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    return connection


def funnel(
    connection: sqlite3.Connection,
    steps: Iterable[str],
    experiment_name: str | None = None,
) -> list[FunnelStep]:
    steps = list(steps)
    if not steps:
        raise ValueError("At least one funnel step is required")
    placeholders = ",".join("?" for _ in steps)
    query = f"""
        SELECT ev.user_id, ev.event_name, ev.event_timestamp
        FROM events ev
        WHERE ev.event_name IN ({placeholders})
    """
    params: list[object] = list(steps)
    if experiment_name:
        query += " AND EXISTS (SELECT 1 FROM experiments e WHERE e.user_id = ev.user_id AND e.experiment_name = ?)"
        params.append(experiment_name)

    timelines: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in connection.execute(query, params):
        timelines[row["user_id"]].append((row["event_name"], row["event_timestamp"]))

    eligible: set[str] = set(timelines)
    ordered_users: list[set[str]] = []
    for step in steps:
        reached: set[str] = set()
        for user_id, timeline in timelines.items():
            timeline.sort(key=lambda item: item[1])
            for event_name, timestamp in timeline:
                if event_name != step:
                    continue
                if step == steps[0]:
                    reached.add(user_id)
                    break
                previous_step = steps[steps.index(step) - 1]
                if any(
                    earlier_name == previous_step and earlier_timestamp < timestamp
                    for earlier_name, earlier_timestamp in timeline
                ):
                    reached.add(user_id)
                    break
        eligible = reached if not ordered_users else reached & ordered_users[-1]
        ordered_users.append(eligible)

    results: list[FunnelStep] = []
    for index, (step, step_users) in enumerate(zip(steps, ordered_users)):
        start_count = len(ordered_users[0])
        previous_count = len(ordered_users[index - 1]) if index else len(step_users)
        results.append(
            FunnelStep(
                event_name=step,
                users=len(step_users),
                conversion_from_start=len(step_users) / start_count if start_count else 0.0,
                conversion_from_previous=len(step_users) / previous_count if previous_count else 0.0,
            )
        )
    return results


def retention(
    connection: sqlite3.Connection,
    max_weeks: int = 8,
) -> list[dict[str, object]]:
    if max_weeks < 1:
        raise ValueError("max_weeks must be at least 1")
    rows = connection.execute(
        """
        SELECT u.id AS user_id, u.signup_date, ev.event_date
        FROM users u
        LEFT JOIN (
            SELECT DISTINCT user_id, date(event_timestamp) AS event_date
            FROM events
            WHERE event_name = 'engaged'
        ) ev ON ev.user_id = u.id
        """
    ).fetchall()

    cohorts: dict[date, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in rows:
        signup = date.fromisoformat(row["signup_date"])
        cohort = signup - timedelta(days=signup.weekday())
        cohorts[cohort]["size"].add(row["user_id"])
        if row["event_date"]:
            active = date.fromisoformat(row["event_date"])
            elapsed = (active - signup).days
            week = elapsed // 7
            if 1 <= week <= max_weeks:
                cohorts[cohort][f"week_{week}"].add(row["user_id"])

    output: list[dict[str, object]] = []
    for cohort in sorted(cohorts):
        size = len(cohorts[cohort]["size"])
        record: dict[str, object] = {"cohort": cohort.isoformat(), "cohort_size": size}
        for week in range(1, max_weeks + 1):
            users = len(cohorts[cohort].get(f"week_{week}", set()))
            record[f"week_{week}"] = users / size if size else 0.0
        output.append(record)
    return output


def experiment_comparison(
    connection: sqlite3.Connection,
    experiment_name: str,
    target_event: str,
) -> ExperimentComparison:
    variants = ("control", "treatment")
    results: dict[str, ExperimentResult] = {}
    for variant in variants:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS users,
                SUM(
                    EXISTS (
                        SELECT 1 FROM events ev
                        WHERE ev.user_id = e.user_id
                          AND ev.event_name = ?
                    )
                ) AS conversions
            FROM experiments e
            WHERE e.experiment_name = ? AND e.variant = ?
            """,
            (target_event, experiment_name, variant),
        ).fetchone()
        users = int(row["users"])
        conversions = int(row["conversions"])
        results[variant] = ExperimentResult(
            variant=variant,
            users=users,
            conversions=conversions,
            conversion_rate=conversions / users if users else 0.0,
        )

    control = results["control"]
    treatment = results["treatment"]
    if not control.users or not treatment.users:
        raise ValueError("Both control and treatment variants must contain users")

    p1 = control.conversion_rate
    p2 = treatment.conversion_rate
    pooled = (control.conversions + treatment.conversions) / (
        control.users + treatment.users
    )
    standard_error = math.sqrt(
        pooled * (1 - pooled) * (1 / control.users + 1 / treatment.users)
    )
    z_score = (p2 - p1) / standard_error if standard_error else 0.0
    p_value = math.erfc(abs(z_score) / math.sqrt(2))

    absolute_lift = p2 - p1
    relative_lift = absolute_lift / p1 if p1 else 0.0
    difference_se = math.sqrt(
        p1 * (1 - p1) / control.users + p2 * (1 - p2) / treatment.users
    )
    margin = 1.96 * difference_se
    expected_control = (control.users + treatment.users) / 2
    expected_treatment = expected_control
    srm_chi_square = (
        (control.users - expected_control) ** 2 / expected_control
        + (treatment.users - expected_treatment) ** 2 / expected_treatment
    )
    srm_p_value = math.erfc(math.sqrt(srm_chi_square / 2))
    return ExperimentComparison(
        control=control,
        treatment=treatment,
        absolute_lift=absolute_lift,
        relative_lift=relative_lift,
        z_score=z_score,
        p_value=p_value,
        ci_low=absolute_lift - margin,
        ci_high=absolute_lift + margin,
        srm_observed_control=control.users / (control.users + treatment.users),
        srm_observed_treatment=treatment.users / (control.users + treatment.users),
        srm_p_value=srm_p_value,
    )
