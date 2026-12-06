-- ============================================
-- SCM Optimization Database
-- Basic tables for VRP
-- ============================================

-- 1. Depots
CREATE TABLE IF NOT EXISTS depots (
    depot_id SERIAL PRIMARY KEY,
    depot_name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    location GEOGRAPHY(POINT, 4326) NOT NULL
);

-- 2. Customers
CREATE TABLE IF NOT EXISTS customers (
    customer_id SERIAL PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    demand INTEGER NOT NULL DEFAULT 0,
    service_time INTEGER NOT NULL DEFAULT 0,
    location GEOGRAPHY(POINT, 4326) NOT NULL
);

-- 3. Vehicles
CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id SERIAL PRIMARY KEY,
    vehicle_name VARCHAR(100) NOT NULL,
    capacity INTEGER NOT NULL,
    start_depot_id INTEGER NOT NULL,
    end_depot_id INTEGER NOT NULL,

    CONSTRAINT fk_vehicle_start_depot
        FOREIGN KEY (start_depot_id)
        REFERENCES depots(depot_id),

    CONSTRAINT fk_vehicle_end_depot
        FOREIGN KEY (end_depot_id)
        REFERENCES depots(depot_id)
);

-- Spatial indexes
CREATE INDEX IF NOT EXISTS idx_depots_location
    ON depots USING GIST(location);

CREATE INDEX IF NOT EXISTS idx_customers_location
    ON customers USING GIST(location);
