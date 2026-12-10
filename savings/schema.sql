CREATE TABLE IF NOT EXISTS scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    target TEXT NOT NULL,
    initial TEXT NOT NULL,
    contribution TEXT NOT NULL,
    rate TEXT NOT NULL,
    months INTEGER NOT NULL CHECK (months BETWEEN 1 AND 600),
    created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS example_imports (
    example_key TEXT PRIMARY KEY,
    scenario_id INTEGER REFERENCES scenarios(id) ON DELETE SET NULL
);
