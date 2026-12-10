"""SQLite storage and transactional import of the bundled examples."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext

from .calculations import Parameters, validate


@dataclass(frozen=True)
class Scenario:
    id: int
    parameters: Parameters
    created_on: str
    is_example: bool


def connection():
    if "database" not in g:
        database = sqlite3.connect(current_app.config["DATABASE"])
        database.row_factory = sqlite3.Row
        database.execute("PRAGMA foreign_keys = ON")
        g.database = database
    return g.database


def close(_error=None):
    database = g.pop("database", None)
    if database is not None:
        database.close()


def initialize():
    connection().executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


def from_row(row):
    parameters, errors = validate(dict(row))
    if errors:
        raise ValueError(f"Недопустимые параметры сценария №{row['id']}.")
    return Scenario(row["id"], parameters, row["created_on"], bool(row["is_example"]))


SELECT_SCENARIO = """
    SELECT scenarios.*, example_imports.scenario_id IS NOT NULL AS is_example
    FROM scenarios
    LEFT JOIN example_imports ON example_imports.scenario_id = scenarios.id
"""


def all_scenarios():
    rows = connection().execute(f"{SELECT_SCENARIO} ORDER BY is_example, scenarios.id")
    return [from_row(row) for row in rows]


def get_scenario(scenario_id):
    row = connection().execute(
        f"{SELECT_SCENARIO} WHERE scenarios.id = ?", (scenario_id,)
    ).fetchone()
    return from_row(row) if row is not None else None


def insert(database, parameters, created_on):
    values = {**parameters.form_values(), "created_on": created_on}
    cursor = database.execute(
        """
        INSERT INTO scenarios (name, target, initial, contribution, rate, months, created_on)
        VALUES (:name, :target, :initial, :contribution, :rate, :months, :created_on)
        """,
        values,
    )
    return cursor.lastrowid


def save(parameters, created_on, scenario_id=None):
    database = connection()
    with database:
        if scenario_id is None:
            return insert(database, parameters, created_on)
        cursor = database.execute(
            """
            UPDATE scenarios
            SET name = :name, target = :target, initial = :initial,
                contribution = :contribution, rate = :rate, months = :months
            WHERE id = :id
            """,
            {**parameters.form_values(), "id": scenario_id},
        )
        return scenario_id if cursor.rowcount else None


def delete(scenario_id):
    database = connection()
    with database:
        cursor = database.execute("DELETE FROM scenarios WHERE id = ?", (scenario_id,))
    return bool(cursor.rowcount)


def seed_examples():
    source = Path(__file__).resolve().parents[1] / "examples" / "scenarios.json"
    examples = json.loads(source.read_text(encoding="utf-8"))
    database = connection()
    existing = {row["example_key"] for row in database.execute("SELECT example_key FROM example_imports")}
    pending = [example for example in examples if example["key"] not in existing]
    if not pending:
        return 0

    count = 0
    with database:
        database.execute("BEGIN IMMEDIATE")
        for example in pending:
            recorded = database.execute(
                "SELECT 1 FROM example_imports WHERE example_key = ?", (example["key"],)
            ).fetchone()
            if recorded:
                continue
            parameters, errors = validate(example)
            if errors:
                raise ValueError(f"Некорректный учебный сценарий {example['key']}: {errors}")
            created_on = date.fromisoformat(example["created_on"]).isoformat()
            scenario_id = insert(database, parameters, created_on)
            database.execute(
                "INSERT INTO example_imports (example_key, scenario_id) VALUES (?, ?)",
                (example["key"], scenario_id),
            )
            count += 1
    return count


@click.command("seed-examples")
@with_appcontext
def seed_command():
    click.echo(f"Добавлено учебных сценариев: {seed_examples()}")
