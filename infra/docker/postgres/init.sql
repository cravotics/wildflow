-- Initialize databases for WildFlow services
CREATE DATABASE wildflow;
CREATE DATABASE phoenix;

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE wildflow TO temporal;
GRANT ALL PRIVILEGES ON DATABASE phoenix TO temporal;