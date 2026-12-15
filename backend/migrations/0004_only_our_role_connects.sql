-- By default every role of the server may connect to every database. The payment platform and Kavach
-- use separate databases, and neither role may open the other one.
DO $$
BEGIN
    EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', current_database());
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO kavach_pay_app', current_database());
END $$;
