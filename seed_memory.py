from vanna.core.tool import ToolContext
from vanna.core.user import User, RequestContext
from vanna_setup import get_agent

QA_PAIRS = [
    {
        "question": "How many patients do we have?",
        "sql": "SELECT COUNT(*) AS total_patients FROM patients",
    },
    {
        "question": "List all female patients",
        "sql": "SELECT first_name, last_name, city FROM patients WHERE gender = 'F' ORDER BY last_name",
    },
    {
        "question": "Which city has the most patients?",
        "sql": "SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC LIMIT 1",
    },
    {
        "question": "Show patient count by city",
        "sql": "SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC",
    },
    {
        "question": "List all doctors and their specializations",
        "sql": "SELECT name, specialization, department FROM doctors ORDER BY specialization, name",
    },
    {
        "question": "Which doctor has the most appointments?",
        "sql": "SELECT d.name, COUNT(a.id) AS appointment_count FROM doctors d JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id ORDER BY appointment_count DESC LIMIT 1",
    },
    {
        "question": "Show number of appointments per doctor",
        "sql": "SELECT d.name, d.specialization, COUNT(a.id) AS appointment_count FROM doctors d LEFT JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id ORDER BY appointment_count DESC",
    },
    {
        "question": "How many cancelled appointments are there?",
        "sql": "SELECT COUNT(*) AS cancelled_count FROM appointments WHERE status = 'Cancelled'",
    },
    {
        "question": "Show appointment count by status",
        "sql": "SELECT status, COUNT(*) AS count FROM appointments GROUP BY status ORDER BY count DESC",
    },
    {
        "question": "Show monthly appointment count for the past 6 months",
        "sql": "SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS count FROM appointments WHERE appointment_date >= date('now', '-6 months') GROUP BY month ORDER BY month",
    },
    {
        "question": "What is the total revenue?",
        "sql": "SELECT SUM(total_amount) AS total_revenue FROM invoices",
    },
    {
        "question": "Show revenue by doctor",
        "sql": "SELECT d.name, SUM(i.total_amount) AS total_revenue FROM invoices i JOIN appointments a ON a.patient_id = i.patient_id JOIN doctors d ON d.id = a.doctor_id GROUP BY d.id ORDER BY total_revenue DESC",
    },
    {
        "question": "Show all unpaid invoices",
        "sql": "SELECT i.id, p.first_name, p.last_name, i.total_amount, i.status FROM invoices i JOIN patients p ON p.id = i.patient_id WHERE i.status IN ('Pending', 'Overdue') ORDER BY i.invoice_date",
    },
    {
        "question": "Show appointments in the last 3 months",
        "sql": "SELECT a.id, p.first_name, p.last_name, d.name AS doctor_name, a.appointment_date, a.status FROM appointments a JOIN patients p ON p.id = a.patient_id JOIN doctors d ON d.id = a.doctor_id WHERE a.appointment_date >= date('now', '-3 months') ORDER BY a.appointment_date DESC",
    },
    {
        "question": "Show revenue trend by month",
        "sql": "SELECT strftime('%Y-%m', invoice_date) AS month, SUM(total_amount) AS revenue FROM invoices GROUP BY month ORDER BY month",
    },
]


def main():
    import uuid
    from vanna.core.tool import ToolContext
    from vanna.core.user import User

    print("🔧  Initialising Vanna 2.0 agent …")
    agent, memory = get_agent()

    tool_context = ToolContext(
        user=User(id="default", name="Clinic Staff"),
        conversation_id="seed-session",
        request_id=str(uuid.uuid4()),
        agent_memory=memory,
    )

    print(f"📚  Seeding {len(QA_PAIRS)} question-SQL pairs …\n")

    success_count = 0
    for i, pair in enumerate(QA_PAIRS, 1):
        try:
            memory.save_tool_usage(
                question=pair["question"],
                tool_name="run_sql",
                args={"sql": pair["sql"]},
                context=tool_context,
                success=True,
            )
            print(f"  [{i:02d}] ✅  {pair['question']}")
            success_count += 1
        except Exception as exc:
            print(f"  [{i:02d}] ❌  {pair['question']}\n       Error: {exc}")

    print(f"\n✅  Done. {success_count}/{len(QA_PAIRS)} pairs seeded successfully.")


if __name__ == "__main__":
    main()