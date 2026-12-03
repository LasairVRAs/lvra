-- Claude wrote this for issue #104 (2026-12-03)
-- HFS approved. We're adding fields from rubin schema v11.2
BEGIN;

ALTER TABLE features ADD COLUMN exposuretime REAL;
ALTER TABLE features ADD COLUMN pixelflags_spike INTEGER;
ALTER TABLE features ADD COLUMN templateinstrument TEXT;
ALTER TABLE features ADD COLUMN templateversion INTEGER;
ALTER TABLE features ADD COLUMN mixedinstruments INTEGER;
ALTER TABLE features ADD COLUMN templatemjdmin REAL;
ALTER TABLE features ADD COLUMN templatemjdmean REAL;
ALTER TABLE features ADD COLUMN templatemjdmax REAL;

COMMIT;
