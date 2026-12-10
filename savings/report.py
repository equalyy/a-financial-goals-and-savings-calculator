"""View data for goal cards, comparative charts, and monthly tables."""

from dataclasses import dataclass
from decimal import Decimal
from functools import cached_property

from .calculations import Projection, format_units, project
from .db import Scenario


@dataclass(frozen=True)
class GoalReport:
    scenario: Scenario

    @cached_property
    def projection(self) -> Projection:
        return project(self.scenario.parameters)

    @property
    def progress(self):
        return min(100, 100 * self.projection.final // self.scenario.parameters.target)


def comparison_data(reports):
    longest = max((report.scenario.parameters.months for report in reports), default=0)
    largest = max((report.projection.final for report in reports), default=0)
    # Chart.js uses JavaScript numbers. Very large balances share a common scale
    # so the graph stays readable while the table keeps the exact kopeck values.
    exponent = len(format(Decimal(largest), "f")) - 5 if largest >= 10 ** 17 else 0
    divider = 100 * 10 ** exponent
    series = []
    for report in reports:
        balances = report.projection.balances
        series.append({
            "name": report.scenario.parameters.name,
            "points": [amount / divider for amount in balances],
            "amounts": [format_units(amount) for amount in balances],
        })
    return {
        "months": list(range(longest + 1)),
        "series": series,
        "exponent": exponent,
    }
