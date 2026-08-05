-- Watchlist: lets someone CC a colleague/manager on a ticket's updates.
-- Safe to re-run.

CREATE TABLE IF NOT EXISTS ticket_watchers (
    watcher_id     SERIAL PRIMARY KEY,
    ticket_id      INTEGER NOT NULL REFERENCES tickets(ticket_id) ON DELETE CASCADE,
    watcher_email  TEXT NOT NULL,
    added_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (ticket_id, watcher_email)
);

-- Same as the grants we ran for tickets/ticket_messages -- the app's
-- service principal needs explicit access to any new table.
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE ticket_watchers TO "7cd36c04-3705-4023-a459-247b38579a68";
GRANT USAGE, SELECT ON SEQUENCE ticket_watchers_watcher_id_seq TO "7cd36c04-3705-4023-a459-247b38579a68";
