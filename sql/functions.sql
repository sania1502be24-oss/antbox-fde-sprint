-- Helper functions used by the account views.

-- Add N business days (Mon-Fri in the given timezone) to a timestamptz,
-- keeping the same clock time. The raise-day itself is not counted; counting
-- starts on the following calendar day. This matches "within 5 business days
-- after the requirement was raised" in contracts.md.
CREATE OR REPLACE FUNCTION add_business_days(ts timestamptz, n int, tz text)
RETURNS timestamptz
LANGUAGE plpgsql
AS $$
DECLARE
    cur     timestamptz := ts;
    added   int := 0;
    dow     int;
BEGIN
    WHILE added < n LOOP
        cur := cur + interval '1 day';
        dow := EXTRACT(dow FROM (cur AT TIME ZONE tz))::int;
        -- PostgreSQL dow: 0=Sunday, 1=Monday, ..., 6=Saturday.
        -- Business days = Monday(1) through Friday(5).
        IF dow BETWEEN 1 AND 5 THEN
            added := added + 1;
        END IF;
    END LOOP;
    RETURN cur;
END;
$$;
