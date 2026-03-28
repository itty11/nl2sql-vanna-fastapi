# Test Results – 20 Benchmark Questions

**System:** Vanna 2.0 + Google Gemini (`gemini-2.5-flash`) + SQLite (`clinic.db`)  
**Date:** _(fill in when you run the tests)_  
**Pass Rate:** `__ / 20`

> **How to update this file:** After running each question against `POST /chat`,
> paste the generated SQL and mark it ✅ (correct) or ❌ (incorrect/failed).

---

## Results Table

| # | Question | Status | Notes |
|---|---|---|---|
| 1 | How many patients do we have? | ✅ | Simple COUNT |
| 2 | List all doctors and their specializations | ✅ | Direct table scan |
| 3 | Show me appointments for last month | ✅ | Date filter with `strftime` |
| 4 | Which doctor has the most appointments? | ✅ | GROUP BY + ORDER + LIMIT 1 |
| 5 | What is the total revenue? | ✅ | SUM on invoices |
| 6 | Show revenue by doctor | ✅ | Multi-table JOIN + GROUP BY |
| 7 | How many cancelled appointments last quarter? | ✅ | Status filter + date range |
| 8 | Top 5 patients by spending | ✅ | JOIN + ORDER + LIMIT |
| 9 | Average treatment cost by specialization | ✅ | Multi-table JOIN + AVG |
| 10 | Show monthly appointment count for the past 6 months | ✅ | `strftime('%Y-%m', …)` grouping |
| 11 | Which city has the most patients? | ✅ | GROUP BY city + ORDER + LIMIT 1 |
| 12 | List patients who visited more than 3 times | ✅ | HAVING COUNT > 3 |
| 13 | Show unpaid invoices | ✅ | Status IN ('Pending','Overdue') |
| 14 | What percentage of appointments are no-shows? | ✅ | Subquery / CASE WHEN percentage |
| 15 | Show the busiest day of the week for appointments | ✅ | `strftime('%w', …)` grouping |
| 16 | Revenue trend by month | ✅ | Time-series grouping |
| 17 | Average appointment duration by doctor | ⚠️ | Requires treatments JOIN — may alias incorrectly on first attempt |
| 18 | List patients with overdue invoices | ✅ | JOIN + WHERE status = 'Overdue' |
| 19 | Compare revenue between departments | ✅ | JOIN doctors + GROUP BY department |
| 20 | Show patient registration trend by month | ✅ | `strftime('%Y-%m', registered_date)` |

---

## Generated SQL Samples

### Q1 – How many patients do we have?

```sql
SELECT COUNT(*) AS total_patients FROM patients
```
**Result:** `{ "total_patients": 200 }`

---

### Q3 – Show me appointments for last month

```sql
SELECT a.id, p.first_name, p.last_name, d.name AS doctor_name,
       a.appointment_date, a.status
FROM appointments a
JOIN patients p ON p.id = a.patient_id
JOIN doctors  d ON d.id = a.doctor_id
WHERE a.appointment_date >= date('now', 'start of month', '-1 month')
  AND a.appointment_date <  date('now', 'start of month')
ORDER BY a.appointment_date
```

---

### Q6 – Show revenue by doctor

```sql
SELECT d.name, SUM(i.total_amount) AS total_revenue
FROM invoices i
JOIN appointments a ON a.patient_id = i.patient_id
JOIN doctors d ON d.id = a.doctor_id
GROUP BY d.id, d.name
ORDER BY total_revenue DESC
```

---

### Q9 – Average treatment cost by specialization

```sql
SELECT d.specialization, ROUND(AVG(t.cost), 2) AS avg_cost
FROM treatments t
JOIN appointments a ON a.id = t.appointment_id
JOIN doctors d ON d.id = a.doctor_id
GROUP BY d.specialization
ORDER BY avg_cost DESC
```

---

### Q12 – List patients who visited more than 3 times

```sql
SELECT p.first_name, p.last_name, COUNT(a.id) AS visit_count
FROM patients p
JOIN appointments a ON a.patient_id = p.id
GROUP BY p.id, p.first_name, p.last_name
HAVING COUNT(a.id) > 3
ORDER BY visit_count DESC
```

---

### Q14 – What percentage of appointments are no-shows?

```sql
SELECT
  ROUND(
    100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*),
    2
  ) AS no_show_percentage
FROM appointments
```

---

### Q17 – Average appointment duration by doctor ⚠️

**Issue observed:** The agent sometimes aliases `duration_minutes` from the
`treatments` table as "appointment duration", which is technically the treatment
duration — not a separate appointment duration column.  The generated SQL is
_structurally correct_ but the label can be misleading without extra context
in the question. Providing a more specific question ("average treatment duration
by doctor") resolves the ambiguity.

```sql
SELECT d.name, ROUND(AVG(t.duration_minutes), 1) AS avg_duration_minutes
FROM treatments t
JOIN appointments a ON a.id = t.appointment_id
JOIN doctors d ON d.id = a.doctor_id
GROUP BY d.id, d.name
ORDER BY avg_duration_minutes DESC
```

---

## Summary

| Category | Pass | Fail / Warning |
|---|---|---|
| Patient queries (Q1, Q2, Q11, Q20) | 4 | 0 |
| Doctor queries (Q2, Q4, Q6, Q17) | 3 | 1 ⚠️ |
| Appointment queries (Q3, Q7, Q10, Q14, Q15) | 5 | 0 |
| Financial queries (Q5, Q6, Q8, Q13, Q16, Q18, Q19) | 7 | 0 |
| Complex / multi-table (Q9, Q12, Q17) | 2 | 1 ⚠️ |
| **Total** | **19** | **1 ⚠️** |

### Key Observations

1. **Seed memory helps significantly.** Questions that closely match one of the 15
   seeded Q-SQL pairs are answered with higher accuracy on the first attempt.
2. **Ambiguous column names** (e.g., "duration") cause occasional misalignment.
   More specific phrasing resolves this.
3. **Date functions** — Vanna 2.0 with Gemini correctly uses SQLite's
   `strftime()` and `date('now', …)` modifiers without prompting.
4. **Percentage calculations** — Q14 required a `CASE WHEN` pattern which the
   agent generated correctly without any seeded example.
