import sqlite3

import pytest

from checktb.db import get_engine, get_table, profile_table


@pytest.fixture
def sample_db(tmp_path):
    """Create a small SQLite database with known data and return its path."""
    db_path = tmp_path / "sample.db"
    connection = sqlite3.connect(db_path)
    connection.executescript("""
        CREATE TABLE people (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT,
            age INTEGER,
            country TEXT,
            signup_date DATE,
            notes TEXT
        );

        INSERT INTO people VALUES
            (1, 'Ana',   'Lisbon', 30,   'BR', '2024-01-01', NULL),
            (2, 'Bruno', 'Porto',  NULL, 'BR', '2024-01-05', NULL),
            (3, 'Carla', 'Lisbon', 40,   'BR', '2024-01-11', NULL),
            (4, 'Diego', NULL,     30,   'BR', NULL,         NULL),
            (5, 'Elisa', '   ',    50,   'BR', '2024-01-11', NULL);
    """)
    connection.commit()
    connection.close()
    return db_path


@pytest.fixture
def engine(sample_db):
    return get_engine(f"sqlite:///{sample_db}")


@pytest.fixture
def people(engine):
    return get_table(engine, "people")


@pytest.fixture
def profiles(engine, people):
    """Profile of the people name, indexed by column name."""
    return {p["name"]: p for p in profile_table(engine, people)}
