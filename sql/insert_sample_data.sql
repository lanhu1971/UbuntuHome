-- Reset sample data
TRUNCATE TABLE vehicles, customers, depots RESTART IDENTITY CASCADE;

-- Depot
INSERT INTO depots
    (depot_name, address, location)
VALUES
    (
        'Osaka Depot',
        'Sample Osaka Depot',
        ST_SetSRID(ST_MakePoint(135.5023, 34.6937), 4326)::geography
    );

-- Customers
INSERT INTO customers
    (customer_name, address, demand, service_time, location)
VALUES
    (
        'Customer A',
        'Sample A',
        10,
        10,
        ST_SetSRID(ST_MakePoint(135.5150, 34.7050), 4326)::geography
    ),
    (
        'Customer B',
        'Sample B',
        15,
        15,
        ST_SetSRID(ST_MakePoint(135.4800, 34.6800), 4326)::geography
    ),
    (
        'Customer C',
        'Sample C',
        20,
        10,
        ST_SetSRID(ST_MakePoint(135.5300, 34.6750), 4326)::geography
    ),
    (
        'Customer D',
        'Sample D',
        12,
        20,
        ST_SetSRID(ST_MakePoint(135.4900, 34.7150), 4326)::geography
    ),
    (
        'Customer E',
        'Sample E',
        18,
        15,
        ST_SetSRID(ST_MakePoint(135.5500, 34.7000), 4326)::geography
    );

-- Vehicles
INSERT INTO vehicles
    (vehicle_name, capacity, start_depot_id, end_depot_id)
VALUES
    ('Truck 1', 50, 1, 1),
    ('Truck 2', 50, 1, 1);
