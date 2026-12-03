-- Claude wrote this for the round-1 prod switch (2026-12-03)
-- HFS approved
BEGIN;

ALTER TABLE features ADD COLUMN midpointmjdtai REAL;

COMMIT;
