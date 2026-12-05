-- =====================================================================
--  How to run (from the folder that holds the three .tsv files):
--    createdb imdb
--    psql -d imdb -f imdb_database.sql
-- =====================================================================

\set ON_ERROR_STOP on

BEGIN;

-- ---------------------------------------------------------------------
-- Clean slate
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS episode, season, series_genre, series CASCADE;

-- ---------------------------------------------------------------------
-- Staging tables: raw text, exactly as it appears in the files
-- ---------------------------------------------------------------------
CREATE TEMP TABLE stg_series (
    tconst          text,
    title_type      text,
    primary_title   text,
    original_title  text,
    start_year      text,
    end_year        text,
    genres          text
) ON COMMIT DROP;

CREATE TEMP TABLE stg_rating (
    tconst          text,
    average_rating  text,
    num_votes       text
) ON COMMIT DROP;

CREATE TEMP TABLE stg_episode (
    tconst          text,
    parent_tconst   text,
    season_number  text,
    episode_number   text
) ON COMMIT DROP;

-- CSV mode with a tab delimiter and a quote character that never occurs
-- keeps titles byte-for-byte (text mode would strip the backslash from
-- titles like "Re\Visioned"). It accepts \r\n and \n line endings.
\copy stg_series  FROM 'series.tsv'  WITH (FORMAT csv, DELIMITER E'\t', HEADER true, NULL '\N', QUOTE E'\x01')
\copy stg_rating  FROM 'ratings.tsv' WITH (FORMAT csv, DELIMITER E'\t', HEADER true, NULL '\N', QUOTE E'\x01')
\copy stg_episode FROM 'episode.tsv' WITH (FORMAT csv, DELIMITER E'\t', HEADER true, NULL '\N', QUOTE E'\x01')

-- ---------------------------------------------------------------------
-- Schema
-- ---------------------------------------------------------------------

-- SERIES  (tConst, Title, Start Year, End Year, Rating)
CREATE TABLE series (
    tconst          varchar(12)  PRIMARY KEY,
    title           varchar(500) NOT NULL,
    start_year      smallint,                    -- NULL = unknown
    end_year        smallint,                    -- NULL = still running / unknown
    rating          numeric(3,1),                -- NULL = not rated
    num_votes       integer,                     -- votes behind the rating
    CONSTRAINT series_tconst_format CHECK (tconst ~ '^tt[0-9]+$'),
    CONSTRAINT series_years_order   CHECK (end_year IS NULL OR start_year IS NULL
                                           OR end_year >= start_year),
    CONSTRAINT series_rating_range  CHECK (rating BETWEEN 1.0 AND 10.0),
    CONSTRAINT series_votes_nonneg  CHECK (num_votes >= 0)
);

-- GENRE is a multi-valued attribute of Series (a show can have up to 3),
-- so it gets its own table keyed by (series, genre).
CREATE TABLE series_genre (
    tconst          varchar(12)  NOT NULL REFERENCES series (tconst) ON DELETE CASCADE,
    genre           varchar(30)  NOT NULL,
    PRIMARY KEY (tconst, genre)
);

-- SEASON  (Number, Averaged Rating) -- weak entity, identified by its series
CREATE TABLE season (
    series_tconst   varchar(12)  NOT NULL REFERENCES series (tconst) ON DELETE CASCADE,
    season_number   integer      NOT NULL CHECK (season_number >= 0),
    averaged_rating numeric(3,1) CHECK (averaged_rating BETWEEN 1.0 AND 10.0),
    PRIMARY KEY (series_tconst, season_number)
);

-- EPISODE  (tconst, parent tconst, Number)
CREATE TABLE episode (
    tconst          varchar(12)  PRIMARY KEY,
    parent_tconst   varchar(12)  NOT NULL REFERENCES series (tconst) ON DELETE CASCADE,
    season_number   integer,                     -- NULL = season unknown
    episode_number  integer      CHECK (episode_number >= 0),
    CONSTRAINT episode_tconst_format CHECK (tconst ~ '^tt[0-9]+$'),
    -- "Is a part of" Season: links the episode to its season row.
    -- An episode with an unknown season is still linked to its series.
    CONSTRAINT episode_season_fk FOREIGN KEY (parent_tconst, season_number)
        REFERENCES season (series_tconst, season_number) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------
-- Load the final tables
-- ---------------------------------------------------------------------
INSERT INTO series (tconst, title, start_year, end_year, rating, num_votes)
SELECT s.tconst,
       s.primary_title,
       s.start_year::smallint,
       s.end_year::smallint,
       r.average_rating::numeric(3,1),
       r.num_votes::integer
FROM   stg_series s
LEFT   JOIN stg_rating r ON r.tconst = s.tconst;

INSERT INTO series_genre (tconst, genre)
SELECT DISTINCT s.tconst, g.genre
FROM   stg_series s
CROSS  JOIN LATERAL unnest(string_to_array(s.genres, ',')) AS g(genre)
WHERE  s.genres IS NOT NULL;

-- Seasons come from the distinct (series, season number) pairs in
-- episode.tsv. Averaged Rating = mean of the season's episode ratings,
-- for any episode that has a row in ratings.tsv; otherwise NULL.
INSERT INTO season (series_tconst, season_number, averaged_rating)
SELECT e.parent_tconst,
       e.season_number::integer,
       round(avg(r.average_rating::numeric), 1)
FROM   stg_episode e
JOIN   series s           ON s.tconst = e.parent_tconst
LEFT   JOIN stg_rating r  ON r.tconst = e.tconst
WHERE  e.season_number IS NOT NULL
GROUP  BY e.parent_tconst, e.season_number::integer;

-- Episodes whose parent is not in series.tsv (e.g. mini-series) are
-- skipped and counted in the report below.
INSERT INTO episode (tconst, parent_tconst, season_number, episode_number)
SELECT e.tconst, e.parent_tconst, e.season_number::integer, e.episode_number::integer
FROM   stg_episode e
JOIN   series s ON s.tconst = e.parent_tconst;

-- Load report
SELECT item, rows FROM (VALUES
    (1, 'series',                                   (SELECT count(*) FROM series)),
    (2, 'series with a rating',                     (SELECT count(*) FROM series WHERE rating IS NOT NULL)),
    (3, 'series_genre rows',                        (SELECT count(*) FROM series_genre)),
    (4, 'seasons',                                  (SELECT count(*) FROM season)),
    (5, 'seasons with an averaged rating',          (SELECT count(*) FROM season WHERE averaged_rating IS NOT NULL)),
    (6, 'episodes',                                 (SELECT count(*) FROM episode)),
    (7, 'episodes with unknown season',             (SELECT count(*) FROM episode WHERE season_number IS NULL)),
    (8, 'episodes skipped (parent not in series)',  (SELECT count(*) FROM stg_episode) - (SELECT count(*) FROM episode)),
    (9, 'ratings not matched to a series/episode',  (SELECT count(*) FROM stg_rating r
                                                      WHERE NOT EXISTS (SELECT 1 FROM series  s WHERE s.tconst = r.tconst)
                                                        AND NOT EXISTS (SELECT 1 FROM episode e WHERE e.tconst = r.tconst)))
) AS t(ord, item, rows)
ORDER BY ord;

-- ---------------------------------------------------------------------
-- Indexes (primary keys are already indexed)
-- ---------------------------------------------------------------------
CREATE INDEX idx_episode_season     ON episode (parent_tconst, season_number, episode_number);
CREATE INDEX idx_series_genre_genre ON series_genre (genre);
CREATE INDEX idx_series_start_year  ON series (start_year);
CREATE INDEX idx_series_title_lower ON series (lower(title));

-- ---------------------------------------------------------------------
-- Indexes for performance
-- ---------------------------------------------------------------------

-- idx_series_rating 80.954ms -> 3.788ms
CREATE INDEX idx_series_rating ON series (rating);
-- idx_series_end_year: ~23.333ms -> 8.324ms
CREATE INDEX idx_series_end_year ON series (end_year);
-- idx_series_title: 62.380ms -> 0.162ms
CREATE INDEX idx_series_title ON series (title);
-- idx_series_start_year_title: 15.550ms -> 3.550ms
CREATE INDEX idx_series_start_year_title ON series (start_year, title);

ANALYZE series;
ANALYZE series_genre;
ANALYZE season;
ANALYZE episode;

COMMIT;