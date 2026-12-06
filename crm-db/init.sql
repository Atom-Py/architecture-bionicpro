-- BionicPRO CRM: customers and their prostheses.
-- A customer is linked to the BionicPRO account by login (preferred_username).

CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(200) NOT NULL,
    country VARCHAR(100) NOT NULL
);

CREATE TABLE prostheses (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    model VARCHAR(100) NOT NULL,
    serial_number VARCHAR(50) NOT NULL UNIQUE,
    installed_at DATE NOT NULL
);

INSERT INTO customers (username, full_name, email, country) VALUES
    ('prothetic1', 'Prothetic One', 'prothetic1@example.com', 'Россия'),
    ('prothetic2', 'Prothetic Two', 'prothetic2@example.com', 'Россия'),
    ('prothetic3', 'Prothetic Three', 'prothetic3@example.com', 'Россия'),
    ('john.doe', 'John Doe', 'john@example.com', 'Сербия'),
    ('alex.johnson', 'Alex Johnson', 'alex@example.com', 'Сербия');

INSERT INTO prostheses (customer_id, model, serial_number, installed_at) VALUES
    (1, 'BionicPRO Hand 2', 'BP-H2-0001', '2026-03-12'),
    (1, 'BionicPRO Arm 1', 'BP-A1-0002', '2026-06-01'),
    (2, 'BionicPRO Hand 2', 'BP-H2-0003', '2026-05-20'),
    (3, 'BionicPRO Leg 1', 'BP-L1-0004', '2026-07-15'),
    (4, 'BionicPRO Hand 2', 'BP-H2-0005', '2026-08-03'),
    (5, 'BionicPRO Leg 1', 'BP-L1-0006', '2026-09-10');
