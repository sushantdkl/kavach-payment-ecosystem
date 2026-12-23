-- Evidence for DATA_PROVENANCE_AUDIT.md and ML_TRAINING_STATUS.md. Read-only.
-- Run: kubectl -n kavach-pay exec -i postgres-0 -- psql -U kavach_owner -d kavach_ai_db < docs/audit/evidence/provenance.sql
\pset footer off

\echo == 1. Every window, by the kind of run it belongs to ==
SELECT coalesce(r.purpose, '(no run)') AS purpose,
       CASE WHEN r.purpose = 'collection' THEN coalesce(r.valid::text, 'running') ELSE '' END AS valid,
       count(*) AS windows, count(DISTINCT w.run_id) AS runs,
       min(w.ended_at)::date AS first_day, max(w.ended_at)::date AS last_day
FROM kavach.windows w LEFT JOIN kavach.runs r ON r.id = w.run_id
GROUP BY 1, 2 ORDER BY 1, 2;

\echo == 2. Collection runs by day: the runs before the PIN are kept but marked invalid ==
SELECT started_at::date AS d, count(*) AS runs, count(*) FILTER (WHERE valid) AS valid,
       count(*) FILTER (WHERE NOT valid) AS invalid, min(name) AS first_name, max(name) AS last_name
FROM kavach.runs WHERE purpose = 'collection' GROUP BY 1 ORDER BY 1;

\echo == 3. What the trainer may use, per service and family ==
SELECT w.service, r.family, count(DISTINCT r.id) AS runs, count(*) AS windows,
       round(avg(w.load)::numeric, 2) AS mean_load, round(max(w.load)::numeric, 2) AS max_load,
       max(w.ready) AS max_ready,
       round(100.0 * sum(w.refused) / nullif(sum(w.completed), 0), 2) AS refused_pct,
       round(100.0 * sum(w.failed) / nullif(sum(w.completed), 0), 3) AS failed_pct
FROM kavach.windows w JOIN kavach.runs r ON r.id = w.run_id
WHERE r.purpose = 'collection' AND r.valid AND w.lost = 0 AND w.unread = 0 AND w.ready > 0
GROUP BY 1, 2 ORDER BY 1, 2;

\echo == 4. Offered demand: requests our client sent against arrivals the pods counted ==
WITH per AS (
  SELECT s.service, (r.result -> s.service ->> 'requests')::int AS sent,
         coalesce((r.result -> s.service -> 'statuses' ->> '0')::int, 0) AS no_answer,
         (SELECT sum(arrivals) FROM kavach.windows w WHERE w.run_id = r.id AND w.service = s.service) AS arrived
  FROM kavach.runs r CROSS JOIN (VALUES ('backend-auth'), ('backend-payments')) s(service)
  WHERE r.purpose = 'collection' AND r.valid
)
SELECT service, count(*) AS runs, sum(sent) AS client_sent, sum(no_answer) AS no_answer,
       sum(arrived) AS pods_counted,
       round(100.0 * (sum(arrived) - sum(sent)) / sum(sent), 2) AS difference_pct,
       round(min(100.0 * (arrived - sent) / sent), 2) AS lowest_run_pct,
       round(max(100.0 * (arrived - sent) / sent), 2) AS highest_run_pct
FROM per GROUP BY service;

\echo == 5. Endpoint shares in the training data and whether each has a measured weight ==
SELECT w.service, e.key AS endpoint, sum(e.value::int) AS arrivals,
       round(100.0 * sum(e.value::int) / sum(sum(e.value::int)) OVER (PARTITION BY w.service), 2) AS pct,
       (SELECT round(weight::numeric, 3) FROM kavach.weights k
        WHERE k.service = w.service AND k.endpoint = e.key) AS weight
FROM kavach.windows w JOIN kavach.runs r ON r.id = w.run_id, jsonb_each_text(w.endpoints) e
WHERE r.purpose = 'collection' AND r.valid
GROUP BY 1, 2 ORDER BY 1, 3 DESC;

\echo == 6. Pauses: times that are never training data ==
SELECT id, name, started_at::timestamp(0), finished_at::timestamp(0), left(coalesce(reason, ''), 70) AS reason
FROM kavach.runs WHERE family = 'pause' ORDER BY started_at;

\echo == 7. Models ever trained, and whether one is in use ==
SELECT service, kind, algorithm, state, count(*) AS models,
       min(created_at)::timestamp(0) AS first, max(created_at)::timestamp(0) AS last
FROM kavach.models GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4;
SELECT service, kind, id, algorithm FROM kavach.models WHERE state = 'champion';

\echo == 8. Trainings ==
SELECT id, service, trigger, asked_at::timestamp(0), finished_at::timestamp(0), outcome
FROM kavach.trainings ORDER BY id DESC LIMIT 10;

\echo == 9. Has Kavach ever changed the number of pods, and did any decision use a forecast? ==
SELECT service, mode, result, count(*) FROM kavach.decisions GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;
SELECT service, count(*) FILTER (WHERE forecast IS NOT NULL) AS with_forecast,
       count(*) FILTER (WHERE action = 'scale_up_proactive') AS proactive
FROM kavach.decisions GROUP BY 1;

\echo == 10. Real pod changes, who made them, and how long new pods took to become ready ==
SELECT s.service, coalesce(d.result = 'applied', false) AS by_kavach, s.outcome, count(DISTINCT s.id) AS changes,
       count(p) AS new_pods_ready,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY (p ->> 'seconds')::float)::numeric, 1) AS median_s,
       round(max((p ->> 'seconds')::float)::numeric, 1) AS slowest_s
FROM kavach.scalings s LEFT JOIN kavach.decisions d ON d.id = s.decision_id
LEFT JOIN LATERAL jsonb_array_elements(coalesce(s.pods, '[]')) p ON true
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;
