"""Write route risks and their causes as a Markdown page."""
from datetime import datetime
from zoneinfo import ZoneInfo

TORONTO = ZoneInfo("America/Toronto")
MAX_DETAIL = 160
ICONS = {"high": "🔴 High", "medium": "🟡 Medium", "low": "🟢 Low"}


def _cell(text: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= MAX_DETAIL else text[:MAX_DETAIL - 3].rstrip() + "..."


def _time(moment) -> str:
    return moment.astimezone(TORONTO).strftime("%Y-%m-%d %H:%M") if moment else "never"


def build_report(conn) -> str:
    """Return the report text."""
    routes = conn.execute(
        "SELECT name, risk, reasons FROM route_risks "
        "ORDER BY array_position(ARRAY['high', 'medium', 'low'], risk), route_id"
    ).fetchall()
    disruptions = conn.execute(
        "SELECT severity, kind, place, on_date, detail FROM current_disruptions "
        "ORDER BY severity = 'high' DESC, kind DESC, on_date, place"
    ).fetchall()
    health = conn.execute(
        "SELECT source, status, row_count, last_success FROM source_health"
    ).fetchall()

    at_risk = sum(risk != "low" for _, risk, _ in routes)
    failed = [source for source, status, _, _ in health if status == "failed"]
    lines = [
        "# Freight route risk report",
        "",
        f"Updated {_time(datetime.now(TORONTO))} (Toronto time)",
        "",
        f"**{at_risk} of {len(routes)} routes** may see delays in the next 7 days.",
        "",
    ]
    if failed:
        lines += [f"> ⚠️ Could not update: {', '.join(failed)}. Risks may be out of date.", ""]
    lines += ["| Route | Risk | Why |", "|---|---|---|"]
    lines += [f"| {name} | {ICONS[risk]} | {reasons or 'No problems found'} |"
              for name, risk, reasons in routes]
    lines += ["", "These are example routes, not a real company's network.", "",
              "## All disruptions", ""]
    if disruptions:
        lines += ["| Severity | Type | Place | Date | Detail |", "|---|---|---|---|---|"]
        lines += [
            f"| {severity} | {kind} | {_cell(place)} | {on_date} | {_cell(detail)} |"
            for severity, kind, place, on_date, detail in disruptions
        ]
        lines += ["", "Weather dates are the forecast day. Road dates are the last update."]
    else:
        lines.append("None right now.")
    lines += ["", "## Data sources", "",
              "| Source | Last run | Rows | Last success |", "|---|---|---|---|"]
    lines += [f"| {source} | {status} | {rows} | {_time(last)} |"
              for source, status, rows, last in health]
    return "\n".join(lines) + "\n"
