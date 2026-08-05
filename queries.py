"""
Ticket-related SQL. Kept separate from app.py (routes) and db.py
(connection/pool plumbing) so each file has one job.

ticket_id here is always an int already, thanks to Flask's
<int:ticket_id> converter on the routes that call these functions.
"""

from db import run_query, run_query_one, run_write

# keep in sync with the CHECK constraint on tickets.status / tickets.priority
ALLOWED_STATUSES = ("open", "in_progress", "resolved")
ALLOWED_PRIORITIES = ("low", "medium", "high")


def get_stats():
    """Live counts for the stats bar -- one query, no N+1s."""
    return run_query_one(
        """
        SELECT
            COUNT(*) FILTER (WHERE status = 'open')        AS open_count,
            COUNT(*) FILTER (WHERE status = 'in_progress')  AS in_progress_count,
            COUNT(*) FILTER (WHERE status = 'resolved')     AS resolved_count,
            COUNT(*) FILTER (WHERE priority = 'high')        AS high_priority_count,
            COUNT(*)                                          AS total_count
        FROM tickets
        """
    )


def list_tickets(status=None, priority=None, min_days_open=None):
    """All tickets, newest first, with a live count of their messages.

    status/priority/min_days_open are all optional filters, combinable.
    min_days_open means "opened at least this many days ago" -- useful
    for spotting tickets that have been sitting untouched.
    """
    conditions = []
    params = []

    if status in ALLOWED_STATUSES:
        conditions.append("t.status = %s")
        params.append(status)

    if priority in ALLOWED_PRIORITIES:
        conditions.append("t.priority = %s")
        params.append(priority)

    if min_days_open is not None:
        conditions.append("t.created_at <= now() - (%s * interval '1 day')")
        params.append(min_days_open)

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    sql = f"""
        SELECT t.ticket_id, t.title, t.status, t.priority, t.created_by, t.created_at,
               COUNT(m.message_id) AS message_count
        FROM tickets t
        LEFT JOIN ticket_messages m ON m.ticket_id = t.ticket_id
        {where_clause}
        GROUP BY t.ticket_id
        ORDER BY t.created_at DESC
    """
    return run_query(sql, tuple(params))


def get_ticket(ticket_id: int):
    return run_query_one(
        """
        SELECT ticket_id, title, status, priority, created_by, created_at, client_info
        FROM tickets
        WHERE ticket_id = %s
        """,
        (ticket_id,),
    )


def list_messages(ticket_id: int):
    return run_query(
        """
        SELECT message_id, ticket_id, message_text, author, created_at
        FROM ticket_messages
        WHERE ticket_id = %s
        ORDER BY created_at ASC
        """,
        (ticket_id,),
    )


def create_ticket(title: str, created_by: str, priority: str = "medium", client_info: str | None = None) -> int:
    row = run_write(
        """
        INSERT INTO tickets (title, status, priority, created_by, client_info)
        VALUES (%s, 'open', %s, %s, %s)
        RETURNING ticket_id
        """,
        (title, priority, created_by, client_info),
    )
    return row[0]["ticket_id"]


def add_message(ticket_id: int, message_text: str, author: str) -> int:
    row = run_write(
        """
        INSERT INTO ticket_messages (ticket_id, message_text, author)
        VALUES (%s, %s, %s)
        RETURNING message_id
        """,
        (ticket_id, message_text, author),
    )
    return row[0]["message_id"]


def update_status(ticket_id: int, status: str) -> None:
    run_write(
        "UPDATE tickets SET status = %s WHERE ticket_id = %s",
        (status, ticket_id),
    )


def list_watchers(ticket_id: int):
    return run_query(
        """
        SELECT watcher_id, watcher_email, added_at
        FROM ticket_watchers
        WHERE ticket_id = %s
        ORDER BY added_at ASC
        """,
        (ticket_id,),
    )


def add_watcher(ticket_id: int, watcher_email: str) -> None:
    run_write(
        """
        INSERT INTO ticket_watchers (ticket_id, watcher_email)
        VALUES (%s, %s)
        ON CONFLICT (ticket_id, watcher_email) DO NOTHING
        """,
        (ticket_id, watcher_email),
    )


def remove_watcher(ticket_id: int, watcher_id: int) -> None:
    run_write(
        "DELETE FROM ticket_watchers WHERE watcher_id = %s AND ticket_id = %s",
        (watcher_id, ticket_id),
    )


def search_tickets(text: str, limit: int = 5):
    """Find existing tickets whose title or messages mention `text`, so
    someone about to file a new ticket can spot a duplicate first."""
    pattern = f"%{text}%"
    return run_query(
        """
        SELECT DISTINCT t.ticket_id, t.title, t.status
        FROM tickets t
        LEFT JOIN ticket_messages m ON m.ticket_id = t.ticket_id
        WHERE t.title ILIKE %s OR m.message_text ILIKE %s
        ORDER BY t.ticket_id DESC
        LIMIT %s
        """,
        (pattern, pattern, limit),
    )


def delete_ticket(ticket_id: int) -> None:
    # ticket_messages rows go too, via ON DELETE CASCADE on the FK.
    run_write("DELETE FROM tickets WHERE ticket_id = %s", (ticket_id,))
