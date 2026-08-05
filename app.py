"""
Internal support ticket app. Backed by Lakebase (Postgres) via queries.py --
nothing here is hard-coded, it's all reads/writes to the database.

Routes:
  GET  /                          list all tickets
  GET  /tickets/<id>              view one ticket + its messages
  POST /tickets                   create a new ticket
  POST /tickets/<id>/messages     add a message to a ticket
  POST /tickets/<id>/status       update a ticket's status
"""

import os

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

import queries

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-only-not-for-production")


@app.after_request
def no_cache(response):
    # Without this, hitting the browser Back button after creating a
    # ticket can show a stale cached snapshot of the ticket list instead
    # of re-fetching from Lakebase.
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/")
def list_tickets():
    status_filter = request.args.get("status") or None
    priority_filter = request.args.get("priority") or None

    days_raw = request.args.get("min_days_open", "")
    days_filter = int(days_raw) if days_raw.isdigit() else None

    tickets = queries.list_tickets(status=status_filter, priority=priority_filter, min_days_open=days_filter)
    stats = queries.get_stats()
    return render_template(
        "index.html",
        tickets=tickets,
        stats=stats,
        statuses=queries.ALLOWED_STATUSES,
        priorities=queries.ALLOWED_PRIORITIES,
        selected_status=status_filter or "",
        selected_priority=priority_filter or "",
        selected_days=days_raw,
        filters_active=bool(status_filter or priority_filter or days_filter),
    )


@app.route("/tickets/<int:ticket_id>")
def ticket_detail(ticket_id):
    ticket = queries.get_ticket(ticket_id)
    if ticket is None:
        abort(404)
    messages = queries.list_messages(ticket_id)
    watchers = queries.list_watchers(ticket_id)
    status_index = queries.ALLOWED_STATUSES.index(ticket["status"])
    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        messages=messages,
        watchers=watchers,
        statuses=queries.ALLOWED_STATUSES,
        status_index=status_index,
    )


@app.route("/tickets/search")
def search_tickets():
    """Backs the live 'check for an existing ticket' lookup on the create form."""
    q = request.args.get("q", "").strip()
    if len(q) < 3:
        return jsonify([])
    return jsonify(queries.search_tickets(q))


@app.route("/tickets", methods=["POST"])
def create_ticket():
    title = request.form.get("title", "").strip()
    created_by = request.form.get("created_by", "").strip()
    priority = request.form.get("priority", "medium")

    if not title or not created_by:
        flash("Title and your name/email are both required to open a ticket.", "error")
        return redirect(url_for("list_tickets"))

    if priority not in queries.ALLOWED_PRIORITIES:
        priority = "medium"

    # Auto-captured, not typed by the user -- gives support staff useful
    # context (browser/OS) for free.
    client_info = request.headers.get("User-Agent", "")[:255]

    ticket_id = queries.create_ticket(title, created_by, priority, client_info)
    flash(f"Ticket #{ticket_id} created.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/messages", methods=["POST"])
def add_message(ticket_id):
    if queries.get_ticket(ticket_id) is None:
        abort(404)

    message_text = request.form.get("message_text", "").strip()
    author = request.form.get("author", "").strip()

    if not message_text or not author:
        flash("Message and your name/email are both required.", "error")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    queries.add_message(ticket_id, message_text, author)
    flash("Message added.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/status", methods=["POST"])
def update_status(ticket_id):
    if queries.get_ticket(ticket_id) is None:
        abort(404)

    status = request.form.get("status", "")
    if status not in queries.ALLOWED_STATUSES:
        flash(f"Invalid status: {status!r}", "error")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    queries.update_status(ticket_id, status)
    flash(f"Status updated to {status}.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/watchers", methods=["POST"])
def add_watcher(ticket_id):
    if queries.get_ticket(ticket_id) is None:
        abort(404)

    email = request.form.get("watcher_email", "").strip()
    if not email:
        flash("Enter an email to add a watcher.", "error")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    queries.add_watcher(ticket_id, email)
    flash(f"{email} added as a watcher.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/watchers/<int:watcher_id>/remove", methods=["POST"])
def remove_watcher(ticket_id, watcher_id):
    if queries.get_ticket(ticket_id) is None:
        abort(404)

    queries.remove_watcher(ticket_id, watcher_id)
    flash("Watcher removed.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/delete", methods=["POST"])
def delete_ticket(ticket_id):
    if queries.get_ticket(ticket_id) is None:
        abort(404)

    queries.delete_ticket(ticket_id)
    flash(f"Ticket #{ticket_id} deleted.", "success")
    return redirect(url_for("list_tickets"))


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    host = os.getenv("FLASK_RUN_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_RUN_PORT", 8000))
    app.run(debug=True, host=host, port=port)
