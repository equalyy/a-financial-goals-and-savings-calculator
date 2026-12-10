"""Server-rendered forms and read-only scenario comparison."""

import re
import secrets
from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for,
)

from . import db
from .calculations import FIELD_LABELS, project, validate
from .report import GoalReport, comparison_data


dashboard = Blueprint("goals", __name__)
MOSCOW = timezone(timedelta(hours=3), "Europe/Moscow")
NEW_SCENARIO = {"name": "", "target": "", "initial": "0", "contribution": "0", "rate": "0", "months": "12"}
MAX_COMPARISON = 3


@dashboard.app_context_processor
def template_context():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["_csrf"], "field_labels": FIELD_LABELS}


@dashboard.before_request
def protect_forms():
    if request.method == "POST":
        expected = session.get("_csrf")
        submitted = request.form.get("_csrf", "")
        if not expected or not secrets.compare_digest(expected.encode(), submitted.encode()):
            abort(400, description="Форма устарела. Обновите страницу и попробуйте ещё раз.")


def find_scenario(scenario_id):
    scenario = db.get_scenario(scenario_id) if scenario_id <= 9_223_372_036_854_775_807 else None
    if scenario is None:
        abort(404, description="Этот сценарий больше недоступен.")
    return scenario


def choose_comparison(reports):
    by_id = {str(report.scenario.id): report for report in reports}
    if "compare" not in request.values:
        return reports[:MAX_COMPARISON], None

    selected = list(dict.fromkeys(request.values.getlist("compare_id")))
    if len(selected) > MAX_COMPARISON:
        return [], "Выберите не более трёх сценариев."
    if any(scenario_id not in by_id for scenario_id in selected):
        return [], "Один из выбранных сценариев больше недоступен. Обновите выбор."
    return [by_id[scenario_id] for scenario_id in selected], None


def render_dashboard(scenario=None, values=None, errors=None, result=None, mode="contribution"):
    reports = [GoalReport(saved) for saved in db.all_scenarios()]
    selected, comparison_error = choose_comparison(reports)
    if values is None:
        values = scenario.parameters.form_values() if scenario else NEW_SCENARIO
    if scenario and result is None and not errors:
        result = project(scenario.parameters)
    return render_template(
        "dashboard.html",
        reports=reports,
        selected=selected,
        selected_ids={report.scenario.id for report in selected},
        chart_data=comparison_data(selected),
        comparison_error=comparison_error,
        scenario=scenario,
        values=values,
        errors=errors or {},
        result=result,
        mode=mode,
    )


@dashboard.get("/")
def index():
    if current_app.config["AUTO_SEED"]:
        db.seed_examples()
    raw_id = request.args.get("scenario")
    if raw_id is not None and not re.fullmatch(r"[1-9][0-9]{0,18}", raw_id):
        abort(404, description="Этот сценарий больше недоступен.")
    scenario = find_scenario(int(raw_id)) if raw_id else None
    mode = "term" if request.args.get("mode") == "term" else "contribution"
    return render_dashboard(scenario=scenario, mode=mode)


@dashboard.post("/calculate")
@dashboard.post("/scenarios/<int:scenario_id>/calculate")
def calculate(scenario_id=None):
    scenario = find_scenario(scenario_id) if scenario_id is not None else None
    values = {field: request.form.get(field, "") for field in FIELD_LABELS}
    mode = "term" if request.form.get("mode") == "term" else "contribution"
    parameters, errors = validate(values)
    if errors:
        return render_dashboard(scenario, values, errors=errors, mode=mode), 422

    if request.form.get("action") == "save":
        key = db.save(parameters, datetime.now(MOSCOW).date().isoformat(), scenario_id)
        if key is None:
            abort(404, description="Этот сценарий больше недоступен.")
        flash("Сценарий сохранён.", "calculator")
        return redirect(url_for("goals.index", scenario=key, mode=mode, _anchor="calculator"), code=303)
    return render_dashboard(scenario, values, result=project(parameters), mode=mode)


@dashboard.route("/scenarios/<int:scenario_id>/delete", methods=["GET", "POST"])
def delete(scenario_id):
    scenario = find_scenario(scenario_id)
    if request.method == "POST":
        if not db.delete(scenario_id):
            abort(404, description="Этот сценарий больше недоступен.")
        flash("Сценарий удалён.", "goals")
        return redirect(url_for("goals.index", _anchor="goals"), code=303)
    return render_template("delete.html", scenario=scenario)


@dashboard.app_errorhandler(400)
@dashboard.app_errorhandler(404)
@dashboard.app_errorhandler(413)
def show_error(error):
    messages = {
        400: error.description,
        404: "Проверьте адрес или вернитесь к списку целей.",
        413: "Размер формы превышает допустимый.",
    }
    return render_template("error.html", code=error.code, message=messages[error.code]), error.code
