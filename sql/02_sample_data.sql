-- Non-destructive idempotent seed script.
-- Seeds sample tickets/messages ONLY if the tickets table is currently empty.
-- Safe to run at any point in the project's life -- unlike a TRUNCATE-first
-- approach, this will never delete real data the app has since created.
--
-- If you ever want a full hard reset (e.g. right before recording a demo),
-- do that as its own deliberate, separate step:
--   TRUNCATE TABLE ticket_messages, tickets RESTART IDENTITY CASCADE;
-- Never bake that into the default seed script behavior.

DO $$
BEGIN
  IF (SELECT COUNT(*) FROM tickets) = 0 THEN
    WITH new_tickets AS (
      INSERT INTO tickets (title, status, created_by) VALUES
      ('Cannot Enable CDF on lakebase', 'open', 'sri.gupta@google.com'),
      ('Laptop battery not charging', 'in_progress', 'steve.jobs@apple.com'),
      ('Requesting to Enable MS Copilot Premium License', 'resolved', 'warren.buffet@berkshire.com')
      RETURNING ticket_id, title
    )
    INSERT INTO ticket_messages (ticket_id, message_text, author)
    SELECT nt.ticket_id, m.message_text, m.author
    FROM new_tickets nt
    JOIN (VALUES
      ('Cannot Enable CDF on lakebase', 'Working on a project and wanted to enable CDF for data lake but not happening, can you help?', 'sri.gupta@google.com'),
      ('Cannot Enable CDF on lakebase', 'Can you confirm if you are using Databricks free edition?', 'databricks.support'),
      ('Laptop battery not charging', 'Battery stays at 0% even when plugged into the dock overnight.', 'steve.jobs@apple.com'),
      ('Laptop battery not charging', 'Sending a replacement charger, tracking number will follow.', 'apple_IT.support'),
      ('Requesting to Enable MS Copilot Premium License', 'Need to analyze some financial reports quickly for a leadership meeting from Q2 2026, would love to use Copilot for this?', 'warren.buffet@berkshire.com'),
      ('Requesting to Enable MS Copilot Premium License', 'Access granted, you can download the Copilot app from the company portal and sign in using SSO. Marking this ticket resolved now.', 'berkshire_copilotIT.support')
    ) AS m(title, message_text, author) ON m.title = nt.title;
  END IF;
END $$;
