"""
DeskNotes — Report service
"""
import json
import datetime
from collections import Counter
from backend.database import get_connection
from backend.logger import get_logger

_log = get_logger()


def _get_week_number(d):
    """Return ISO week number for the date."""
    return d.isocalendar()[1]


def _get_date_range(report_type: str):
    """Return (start_date_str, end_date_str) for the given report type."""
    now = datetime.datetime.now()
    today = now.strftime("%Y-%m-%d")

    if report_type == "daily":
        return today, today

    elif report_type == "weekly":
        monday = now - datetime.timedelta(days=now.weekday())
        start = monday.strftime("%Y-%m-%d")
        sunday = monday + datetime.timedelta(days=6)
        return start, sunday.strftime("%Y-%m-%d")

    else:  # monthly
        start = now.strftime("%Y-%m-01")
        if now.month == 12:
            end = datetime.date(now.year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            end = datetime.date(now.year, now.month + 1, 1) - datetime.timedelta(days=1)
        return start, end.strftime("%Y-%m-%d")


def _prev_date_range(report_type: str):
    """Return date range for the previous same-length period."""
    now = datetime.datetime.now()
    if report_type == "daily":
        prev = now - datetime.timedelta(days=1)
        return prev.strftime("%Y-%m-%d"), prev.strftime("%Y-%m-%d")
    elif report_type == "weekly":
        end = now - datetime.timedelta(days=now.weekday() + 1)
        start = end - datetime.timedelta(days=6)
        return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
    else:
        if now.month == 1:
            prev_month = datetime.date(now.year - 1, 12, 1)
        else:
            prev_month = datetime.date(now.year, now.month - 1, 1)
        if prev_month.month == 12:
            end = datetime.date(prev_month.year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            end = datetime.date(prev_month.year, prev_month.month + 1, 1) - datetime.timedelta(days=1)
        return prev_month.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def _account_stats():
    """Return account overview statistics (A1 + A2 + A3 + A4)."""
    conn = get_connection()

    # A1: Total accounts
    total = conn.execute("SELECT COUNT(*) as c FROM accounts").fetchone()["c"]

    # A1: This month new
    month_start = datetime.datetime.now().strftime("%Y-%m-01")
    new_this_month = conn.execute(
        "SELECT COUNT(*) as c FROM accounts WHERE created_at >= ?", (month_start,)
    ).fetchone()["c"]

    # A1: With notes
    with_notes = conn.execute(
        "SELECT COUNT(*) as c FROM accounts WHERE note IS NOT NULL AND note != ''"
    ).fetchone()["c"]

    # A1: With attachments
    with_attachments = conn.execute(
        "SELECT COUNT(*) as c FROM attachments WHERE account_id IS NOT NULL"
    ).fetchone()["c"]

    # A2: Platform distribution
    plat_rows = conn.execute(
        "SELECT platform, COUNT(*) as cnt FROM accounts GROUP BY platform ORDER BY cnt DESC"
    ).fetchall()
    platform_dist = [{"platform": r["platform"], "count": r["cnt"]} for r in plat_rows]

    # A3: Tag statistics (parse comma-separated tags)
    tag_rows = conn.execute("SELECT tags FROM accounts WHERE tags IS NOT NULL AND tags != ''").fetchall()
    tag_counter = Counter()
    for r in tag_rows:
        for t in r["tags"].split(","):
            t2 = t.strip()
            if t2:
                tag_counter[t2] += 1
    top_tags = [{"tag": k, "count": v} for k, v in tag_counter.most_common(10)]

    # A4: Recently updated
    recent = conn.execute(
        "SELECT platform, username, updated_at FROM accounts ORDER BY updated_at DESC LIMIT 5"
    ).fetchall()
    recent_updates = [
        {"platform": r["platform"], "username": r["username"], "updated_at": r["updated_at"]}
        for r in recent
    ]

    conn.close()
    return {
        "total": total,
        "new_this_month": new_this_month,
        "with_notes": with_notes,
        "with_attachments": with_attachments,
        "platform_distribution": platform_dist,
        "top_tags": top_tags,
        "recent_updates": recent_updates,
    }


def _get_prev_period_rate(report_type, prev_start, prev_end):
    """Calculate completion rate for a previous period."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT completed FROM todos WHERE date(completed_at) >= ? AND date(completed_at) <= ?",
        (prev_start, prev_end),
    ).fetchall()
    conn.close()
    total = len(rows)
    if total == 0:
        return None
    done = sum(1 for r in rows if r["completed"])
    return round(done / total * 100, 1)


def generate(report_type: str = "daily") -> str:
    """Generate a report based on type: daily, weekly, monthly."""
    start_date, end_date = _get_date_range(report_type)
    prev_start, prev_end = _prev_date_range(report_type)

    conn = get_connection()
    # All incomplete todos (regardless of creation date) + todos completed in period
    incomplete = conn.execute(
        """SELECT id, title, priority, completed, status, due_date, created_at, completed_at
           FROM todos WHERE completed = 0 ORDER BY created_at"""
    ).fetchall()
    completed_in_period = conn.execute(
        """SELECT id, title, priority, completed, status, due_date, created_at, completed_at
           FROM todos WHERE completed = 1 AND date(completed_at) >= ? AND date(completed_at) <= ?
           ORDER BY completed_at""",
        (start_date, end_date),
    ).fetchall()
    created_count = conn.execute(
        "SELECT COUNT(*) as c FROM todos WHERE date(created_at) >= ? AND date(created_at) <= ?",
        (start_date, end_date),
    ).fetchone()["c"]
    rows = list(incomplete) + list(completed_in_period)

    # B1: Overdue items (all-time, not period-limited)
    overdue_rows = conn.execute(
        """SELECT id, title, due_date FROM todos
           WHERE due_date IS NOT NULL AND due_date < date('now') AND completed = 0
           ORDER BY due_date ASC"""
    ).fetchall()
    conn.close()

    todos = []
    for r in rows:
        todos.append({
            "id": r["id"],
            "title": r["title"],
            "priority": r["priority"],
            "completed": r["completed"],
            "due_date": r["due_date"],
            "created_at": r["created_at"],
            "completed_at": r["completed_at"],
        })

    total = len(todos)
    completed_count = sum(1 for t in todos if t.get("status") == "completed" or t["completed"])
    pending_count = total - completed_count
    rate = round(completed_count / total * 100, 1) if total > 0 else 0

    # B2: Average completion time (days)
    done_todos = [t for t in todos if t["completed"] and t["completed_at"] and t["created_at"]]
    avg_completion_days = 0
    if done_todos:
        total_seconds = sum(
            (datetime.datetime.strptime(t["completed_at"], "%Y-%m-%d %H:%M:%S") -
             datetime.datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S")).total_seconds()
            for t in done_todos
        )
        avg_completion_days = round(total_seconds / len(done_todos) / 86400, 1)

    # Priority distribution
    high = sum(1 for t in todos if t["priority"] == 2)
    medium = sum(1 for t in todos if t["priority"] == 1)
    low = sum(1 for t in todos if t["priority"] == 0)

    # Overdue list
    overdue_list = [
        {"id": r["id"], "title": r["title"], "due_date": r["due_date"]}
        for r in overdue_rows
    ]

    now = datetime.datetime.now()
    if report_type == "daily":
        period = f"{now.strftime('%Y-%m-%d')}（日报）"
    elif report_type == "weekly":
        period = f"{now.year}年第{_get_week_number(now)}周（周报）"
    else:
        period = f"{now.year}年{now.month}月（月报）"

    # C1: Previous period comparison
    prev_rate = _get_prev_period_rate(report_type, prev_start, prev_end)

    result = {
        "period": period,
        "total": total,
        "completed": completed_count,
        "pending": pending_count,
        "rate": rate,
        "priority_distribution": {
            "high": high,
            "medium": medium,
            "low": low,
        },
        "todos": todos,
        "date_range": {"start": start_date, "end": end_date},
        # B1: Overdue
        "overdue_count": len(overdue_list),
        "overdue_list": overdue_list,
        # B2: Completion time
        "avg_completion_days": avg_completion_days,
        # B3: New vs completed in period
        "created_count": created_count,
        "completed_count_in_period": completed_count,
        # C1: Previous period comparison
        "prev_rate": prev_rate,
        # A: Account stats
        "account_stats": _account_stats(),
        # C2: Trend data
        "trend": _trend_data(report_type),
    }
    _log.info(f"Report generated: {period}, total={total}, completed={completed_count}, rate={rate}%")
    return json.dumps(result, ensure_ascii=False)


def generate_custom(start_date: str, end_date: str) -> str:
    """Generate a report for a custom date range (D2)."""
    conn = get_connection()
    incomplete = conn.execute(
        """SELECT id, title, priority, completed, status, due_date, created_at, completed_at
           FROM todos WHERE completed = 0 ORDER BY created_at"""
    ).fetchall()
    completed_in_period = conn.execute(
        """SELECT id, title, priority, completed, status, due_date, created_at, completed_at
           FROM todos WHERE completed = 1 AND date(completed_at) >= ? AND date(completed_at) <= ?
           ORDER BY completed_at""",
        (start_date, end_date),
    ).fetchall()
    created_count = conn.execute(
        "SELECT COUNT(*) as c FROM todos WHERE date(created_at) >= ? AND date(created_at) <= ?",
        (start_date, end_date),
    ).fetchone()["c"]
    rows = list(incomplete) + list(completed_in_period)
    overdue_rows = conn.execute(
        """SELECT id, title, due_date FROM todos
           WHERE due_date IS NOT NULL AND due_date < date('now') AND completed = 0
           ORDER BY due_date ASC"""
    ).fetchall()
    conn.close()

    todos = [{
        "id": r["id"], "title": r["title"], "priority": r["priority"],
        "completed": r["completed"], "due_date": r["due_date"],
        "created_at": r["created_at"], "completed_at": r["completed_at"],
    } for r in rows]

    total = len(todos)
    completed_count = sum(1 for t in todos if t.get("status") == "completed" or t["completed"])
    pending_count = total - completed_count
    rate = round(completed_count / total * 100, 1) if total > 0 else 0

    done_todos = [t for t in todos if t["completed"] and t["completed_at"] and t["created_at"]]
    avg_completion_days = 0
    if done_todos:
        total_seconds = sum(
            (datetime.datetime.strptime(t["completed_at"], "%Y-%m-%d %H:%M:%S") -
             datetime.datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S")).total_seconds()
            for t in done_todos
        )
        avg_completion_days = round(total_seconds / len(done_todos) / 86400, 1)

    high = sum(1 for t in todos if t["priority"] == 2)
    medium = sum(1 for t in todos if t["priority"] == 1)
    low = sum(1 for t in todos if t["priority"] == 0)

    overdue_list = [
        {"id": r["id"], "title": r["title"], "due_date": r["due_date"]}
        for r in overdue_rows
    ]

    period_label = f"{start_date} ~ {end_date}（自定义）"

    result = {
        "period": period_label,
        "total": total, "completed": completed_count, "pending": pending_count, "rate": rate,
        "priority_distribution": {"high": high, "medium": medium, "low": low},
        "todos": todos,
        "date_range": {"start": start_date, "end": end_date},
        "overdue_count": len(overdue_list), "overdue_list": overdue_list,
        "avg_completion_days": avg_completion_days,
        "created_count": created_count, "completed_count_in_period": completed_count,
        "prev_rate": None,
        "account_stats": _account_stats(),
    }
    _log.info(f"Custom report: {period_label}, total={total}")
    return json.dumps(result, ensure_ascii=False)


def _trend_data(report_type: str, weeks: int = 8):
    """Return completion rate for the past N weeks (C2)."""
    if report_type != "weekly":
        return []
    now = datetime.datetime.now()
    # Current week Monday
    this_monday = now - datetime.timedelta(days=now.weekday())
    conn = get_connection()
    result = []
    for i in range(weeks):
        monday = this_monday - datetime.timedelta(weeks=i)
        sunday = monday + datetime.timedelta(days=6)
        rows = conn.execute(
            "SELECT completed FROM todos WHERE date(completed_at) >= ? AND date(completed_at) <= ?",
            (monday.strftime("%Y-%m-%d"), sunday.strftime("%Y-%m-%d")),
        ).fetchall()
        total = len(rows)
        rate = 0
        if total > 0:
            done = sum(1 for r in rows if r["completed"])
            rate = round(done / total * 100, 1)
        result.append({
            "label": f"{monday.month}/{monday.day}",
            "rate": rate,
            "total": total,
        })
    conn.close()
    result.reverse()  # oldest first
    return result
