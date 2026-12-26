"""Write the current disruptions as a Markdown page."""
from datetime import datetime
from zoneinfo import ZoneInfo

TORONTO = ZoneInfo("America/Toronto")
MAX_DETAIL = 160


def _cell(text: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= MAX_DETAIL else text[:MAX_DETAIL - 3].rstrip() + "..."


def _time(moment) -> str:
    return moment.astimezone(TORONTO).strftime("%Y-%m-%d %H:%M") if moment else "never"


def build_report(conn) -> str:
    """Return the report text."""
    disruptions = conn.execute(
        "SELECT severity, kind, place, on_date, detail FROM current_disruptions "
        "ORDER BY severity = 'high' DESC, kind DESC, on_date, place"
    ).fetchall()
    health = conn.execute(
        "SELECT source, status, row_count, last_success FROM source_health"
    ).fetchall()

    high = sum(row[0] == "high" for row in disruptions)
    lines = [
        "# Supply chain disruptions",
        "",
        f"Updated {_time(datetime.now(TORONTO))} (Toronto time)",
        "",
        f"**{high} high** and **{len(disruptions) - high} medium** disruptions.",
        "",
    ]
    if disruptions:
        lines += ["| Severity | Type | Place | Date | Detail |", "|---|---|---|---|---|"]
        lines += [
            f"| {severity} | {kind} | {_cell(place)} | {on_date} | {_cell(detail)} |"
            for severity, kind, place, on_date, detail in disruptions
        ]
        lines += ["", "Weather dates are the forecast day. Road dates are the last update."]
    lines += ["", "## Data sources", "",
              "| Source | Last run | Rows | Last success |", "|---|---|---|---|"]
    lines += [f"| {source} | {status} | {rows} | {_time(last)} |"
              for source, status, rows, last in health]
    return "\n".join(lines) + "\n"
