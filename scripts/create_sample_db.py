import sqlite3

connection = sqlite3.connect("test.db")
connection.executescript("""
    DROP TABLE IF EXISTS customers;

    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        city TEXT,
        age INTEGER,
        country TEXT,
        signup_date DATE,
        notes TEXT
    );

    INSERT INTO customers (id, name, city, age, country, signup_date, notes) VALUES
        (1, 'Ana',     'Lisbon', 34,   'BR', '2024-01-15', NULL),
        (2, 'Bruno',   'Porto',  28,   'BR', '2024-02-03', NULL),
        (3, 'Carla',   'Lisbon', NULL, 'BR', '2024-02-20', NULL),
        (4, 'Diego',   NULL,     45,   'BR', '2024-03-11', NULL),
        (5, 'Elisa',   'Lisbon', 34,   'BR', '2024-03-30', NULL),
        (6, 'Fabio',   'Braga',  NULL, 'BR', '2024-04-02', NULL),
        (7, 'Gabriela','Porto',  51,   'BR', '2024-04-18', NULL),
        (8, 'Hugo',    NULL,     28,   'BR', '2024-05-07', NULL),
        (9, 'Mateus',  '   ',    29,   'BR', '2025-06-10', NULL);
""")
connection.commit()
connection.close()
print("test.db created with table 'customers'")
