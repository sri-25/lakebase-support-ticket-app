-- Adds ticket priority + auto-captured technical context.
-- Safe to run once; guarded so re-running it doesn't error.

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'tickets' AND column_name = 'priority'
  ) THEN
    ALTER TABLE tickets
      ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'
      CHECK (priority IN ('low', 'medium', 'high'));
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'tickets' AND column_name = 'client_info'
  ) THEN
    -- Auto-captured browser User-Agent at creation time. Nullable --
    -- tickets seeded directly via SQL won't have one, and that's fine.
    ALTER TABLE tickets ADD COLUMN client_info TEXT;
  END IF;
END $$;

-- Give the seed tickets some spread across priorities so filtering/stats
-- have something real to show.
UPDATE tickets SET priority = 'high'   WHERE title = 'Cannot Enable CDF on lakebase';
UPDATE tickets SET priority = 'medium' WHERE title = 'Laptop battery not charging';
UPDATE tickets SET priority = 'low'    WHERE title = 'Requesting to Enable MS Copilot Premium License';
