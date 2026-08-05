# Internal Support Desk — Lakebase-Powered AI Support App

Day 1 Bootcamp Homework — a Databricks App backed by Lakebase Postgres for creating and tracking internal support tickets.

**Live app:** https://sriticketingapp-7474650687479467.aws.databricksapps.com

## What it does

- View all support tickets, with live status/priority stats
- Open a ticket and see its full message thread
- Create a new ticket (with a live "does this already exist?" check against past tickets)
- Add a message to an existing ticket
- Update a ticket's status (dropdown, or one-click Mark Resolved / Reopen)
- Filter tickets by status, priority, and how long they've been open
- Add watchers (CC) to a ticket
- Delete a ticket (with confirmation) — cascades its messages

Every one of these reads from or writes to Lakebase directly. Nothing in the UI is hardcoded sample data.

## Screenshots

**All Tickets**
![All tickets](screenshots/10_final_app_list_view.png)

**Ticket detail**
![Ticket detail](screenshots/11_final_app_detail_view.png)

**Lakebase — `tickets` table**
![tickets table](screenshots/08_lakebase_tickets_table.png)

**Lakebase — `ticket_messages` table**
![ticket_messages table](screenshots/09_lakebase_ticket_messages_table.png)

##Demo

https://github.com/user-attachments/assets/5b226e99-f320-42df-9248-e6f180ace9a0

## Architecture

- **App:** Flask, deployed as a Databricks App
- **Database:** Lakebase Postgres (Autoscaling), attached to the app as a resource
- **Auth:** No stored passwords anywhere. The app authenticates to Postgres using short-lived (60-minute) OAuth database credentials generated on-demand via the Databricks SDK, using the app's own service-principal identity. See `app/db.py`.
- **Schema:**
  - `tickets` — ticket_id, title, status, priority, created_by, created_at, client_info
  - `ticket_messages` — message_id, ticket_id (FK → tickets, `ON DELETE CASCADE`), message_text, author, created_at
  - `ticket_watchers` — watcher_id, ticket_id (FK → tickets, `ON DELETE CASCADE`), watcher_email, added_at

## Repo layout

```
app.py          Flask routes
db.py           Lakebase connection pool + OAuth token rotation
queries.py      all SQL
app.yaml        Databricks App deploy config
requirements.txt
templates/      Jinja2 templates
static/         CSS
sql/            schema + seed data + migrations, run in order against Lakebase
screenshots/    submission screenshots
```

The app files sit at the repo root (rather than in a subfolder) because Databricks Apps expects `app.py`/`app.yaml` directly alongside each other in the source path it deploys from.

## Running / deploying

1. Create a Lakebase Postgres project in the Databricks workspace.
2. Run `sql/01_create_schema.sql`, `sql/02_sample_data.sql`, `sql/03_add_priority_and_client_info.sql`, `sql/04_add_watchers.sql` in order, in the Lakebase SQL editor.
3. Create a Databricks App from the **Lakebase Autoscaling app** (Flask) template, attaching the Lakebase project as its database resource.
4. Grant the app's service-principal client ID `SELECT, INSERT, UPDATE, DELETE` on `tickets`, `ticket_messages`, `ticket_watchers` (and `USAGE`/`SELECT` on their sequences).
5. Sync this repo to the app's workspace source path and deploy:
   ```bash
   databricks sync . <workspace-source-path>
   databricks apps deploy <app-name> --source-code-path <workspace-source-path>
   ```

## Reflection

The hardest part wasn't the app logic, it was authentication plumbing: the Lakebase endpoint identifier (`PGENDPOINT`) that's supposed to auto-inject didn't reliably show up once the app was deployed through the CLI rather than the UI, and separately a duplicated `command:` key silently broke `app.yaml`'s YAML parsing — both took reading actual container logs to diagnose rather than guessing. Lakebase is fundamentally different from a normal analytics table because it's built for OLTP, not OLAP: it's optimized for many small, low-latency, single-row reads and writes (create one ticket, add one message) with real relational constraints like foreign keys, whereas a Delta/analytics table is built for large batch aggregations over millions of rows and isn't meant to be hit per-click from a live app. The next feature I'd add is semantic search over tickets using embeddings instead of exact keyword matching, so someone typing "reset my password" would surface a ticket titled "forgot login credentials" — deliberately held off on this for Day 1 since it's likely exactly what the bootcamp's later context-engineering/AI-agent modules are going to cover properly.
