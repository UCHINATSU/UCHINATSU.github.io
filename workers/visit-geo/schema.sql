CREATE TABLE IF NOT EXISTS visit_geo (
  month TEXT NOT NULL,
  country TEXT NOT NULL,
  visits INTEGER NOT NULL DEFAULT 1 CHECK(visits > 0),
  first_day TEXT NOT NULL,
  PRIMARY KEY(month,country)
) WITHOUT ROWID;
