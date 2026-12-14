SELECT
    pr.model_name,
    COUNT(*) AS hasta_sayisi,
    ROUND(AVG((pr.predicted_label = d.outcome)::int), 3) AS accuracy,
    SUM((pr.predicted_label = 1 AND d.outcome = 1)::int) AS dogru_pozitif,
    SUM((pr.predicted_label = 0 AND d.outcome = 1)::int) AS kacirilan_hasta,
    ROUND(
        SUM((pr.predicted_label = 1 AND d.outcome = 1)::int)::numeric
        / NULLIF(SUM(d.outcome), 0), 3
    ) AS recall
FROM predictions pr
JOIN diagnoses d ON d.patient_id = pr.patient_id
GROUP BY pr.model_name
ORDER BY pr.model_name;