CREATE TABLE users (
    id TEXT PRIMARY KEY,
    signup_date DATE NOT NULL,
    country TEXT NOT NULL,
    channel TEXT NOT NULL
);

CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    user_id TEXT NOT NULL,
    event_name TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    session_id TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE experiments (
    user_id TEXT PRIMARY KEY,
    experiment_name TEXT NOT NULL,
    variant TEXT NOT NULL,
    assigned_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
