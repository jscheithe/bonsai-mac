-- Velo, a small bike rental: stations, bikes, members, rentals and repairs.
-- Times are local times as 'YYYY-MM-DD HH:MM:SS'; money is integer cents.

CREATE TABLE stations (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE,
    district TEXT NOT NULL
);

CREATE TABLE bikes (
    id               INTEGER PRIMARY KEY,
    kind             TEXT NOT NULL CHECK (kind IN ('city', 'ebike', 'cargo')),
    home_station_id  INTEGER NOT NULL REFERENCES stations (id),
    in_service_since TEXT NOT NULL
);

CREATE TABLE members (
    id        INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE,
    plan      TEXT NOT NULL CHECK (plan IN ('casual', 'monthly', 'annual')),
    joined_on TEXT NOT NULL              -- 'YYYY-MM-DD'
);

-- A rental that is still out has no ended_at, end_station_id or price_cents yet.
CREATE TABLE rentals (
    id               INTEGER PRIMARY KEY,
    member_id        INTEGER NOT NULL REFERENCES members (id),
    bike_id          INTEGER NOT NULL REFERENCES bikes (id),
    start_station_id INTEGER NOT NULL REFERENCES stations (id),
    end_station_id   INTEGER REFERENCES stations (id),
    started_at       TEXT NOT NULL,
    ended_at         TEXT,
    price_cents      INTEGER
);

-- A repair that is not finished has no fixed_at yet.
CREATE TABLE repairs (
    id          INTEGER PRIMARY KEY,
    bike_id     INTEGER NOT NULL REFERENCES bikes (id),
    reported_at TEXT NOT NULL,
    fixed_at    TEXT,
    cost_cents  INTEGER NOT NULL
);
