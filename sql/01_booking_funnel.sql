-- Q1. Before the checkout redesign, where did website visitors drop off?
-- Period: June 2023 to February 2024 (before the A/B test started).

-- Step A: squash the event log into ONE ROW PER SESSION,
--         with a 1/0 flag for each funnel step the session reached.
WITH session_steps AS (
    SELECT
        session_id,
        MAX(CASE WHEN event_name = 'test_viewed'       THEN 1 ELSE 0 END) AS viewed_test,
        MAX(CASE WHEN event_name = 'added_to_cart'     THEN 1 ELSE 0 END) AS added_to_cart,
        MAX(CASE WHEN event_name = 'checkout_started'  THEN 1 ELSE 0 END) AS started_checkout,
        MAX(CASE WHEN event_name = 'booking_completed' THEN 1 ELSE 0 END) AS completed_booking
    FROM web_events
    WHERE event_time < '2024-03-01'
    GROUP BY session_id
),

-- Step B: add up the flags to get the number of sessions at each step.
funnel AS (
    SELECT
        COUNT(*)               AS sessions,
        SUM(viewed_test)       AS viewed_test,
        SUM(added_to_cart)     AS added_to_cart,
        SUM(started_checkout)  AS started_checkout,
        SUM(completed_booking) AS completed_booking
    FROM session_steps
)

-- Step C: turn counts into conversion rates.
SELECT
    sessions,
    viewed_test,
    added_to_cart,
    started_checkout,
    completed_booking,
    ROUND(100.0 * viewed_test       / sessions,         1) AS pct_view,
    ROUND(100.0 * added_to_cart     / viewed_test,      1) AS pct_cart,
    ROUND(100.0 * started_checkout  / added_to_cart,    1) AS pct_checkout,
    ROUND(100.0 * completed_booking / started_checkout, 1) AS pct_complete,
    ROUND(100.0 * completed_booking / sessions,         2) AS pct_overall
FROM funnel;
