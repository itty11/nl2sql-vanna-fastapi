import sqlite3
import random
from datetime import datetime, timedelta, date

DB_PATH = "clinic.db"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    date_of_birth   DATE,
    gender          TEXT,
    city            TEXT,
    registered_date DATE
);

CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    specialization  TEXT,
    department      TEXT,
    phone           TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER REFERENCES patients(id),
    doctor_id        INTEGER REFERENCES doctors(id),
    appointment_date DATETIME,
    status           TEXT,
    notes            TEXT
);

CREATE TABLE IF NOT EXISTS treatments (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id     INTEGER REFERENCES appointments(id),
    treatment_name     TEXT,
    cost               REAL,
    duration_minutes   INTEGER
);

CREATE TABLE IF NOT EXISTS invoices (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id   INTEGER REFERENCES patients(id),
    invoice_date DATE,
    total_amount REAL,
    paid_amount  REAL,
    status       TEXT
);
"""


FIRST_NAMES = [
    "Aarav","Aditi","Aisha","Akarsh","Akshay","Amelia","Amit","Ananya",
    "Anjali","Arjun","Aryan","Bhavya","Carlos","Chetan","Deepa","Deepak",
    "Dev","Dhruv","Divya","Elena","Emily","Fatima","Gaurav","Harini",
    "Harish","Ishan","James","Jaya","Jessica","Kabir","Karan","Kavya",
    "Keerthi","Kritika","Lakshmi","Lavanya","Manish","Meera","Mihir","Mohan",
    "Nandini","Naveen","Neha","Nikhil","Nisha","Pallavi","Pooja","Pradeep",
    "Pranav","Priya","Rahul","Rajan","Rajesh","Ravi","Rekha","Rohan",
    "Rohit","Sandeep","Sangeetha","Sanjay","Sara","Sarika","Shreya","Shruthi",
    "Sneha","Sonia","Suresh","Tanvi","Tara","Uday","Vaishnavi","Vijay",
    "Vikram","Vinay","Vishal","Yash"
]

LAST_NAMES = [
    "Agarwal","Banerjee","Bhat","Chandrasekhar","Chatterjee","Chaudhary",
    "Chopra","Das","Desai","Deshpande","Fernandez","Gandhi","Ghosh","Goswami",
    "Gupta","Iyer","Jain","Joshi","Kapoor","Kaur","Khan","Kumar","Mahajan",
    "Mehta","Menon","Mishra","Mukherjee","Nair","Naik","Pandey","Patel",
    "Pillai","Rao","Reddy","Saxena","Shah","Sharma","Shukla","Singh","Sinha",
    "Srivastava","Tiwari","Varma","Verma","Yadav"
]

CITIES = [
    "Mumbai","Delhi","Bangalore","Hyderabad","Chennai","Pune","Kolkata","Ahmedabad","Jaipur","Kochi"
]

SPECIALIZATIONS = {
    "Dermatology": "Skin & Hair",
    "Cardiology":  "Heart & Vascular",
    "Orthopedics": "Bone & Joint",
    "General":     "General Medicine",
    "Pediatrics":  "Child Health",
}

DOCTOR_NAMES = [
    ("Dr. Ramesh Kumar",     "Dermatology"),
    ("Dr. Priya Nair",       "Dermatology"),
    ("Dr. Suresh Iyer",      "Dermatology"),
    ("Dr. Anita Sharma",     "Cardiology"),
    ("Dr. Vikram Patel",     "Cardiology"),
    ("Dr. Meena Reddy",      "Cardiology"),
    ("Dr. Arun Joshi",       "Orthopedics"),
    ("Dr. Kavitha Menon",    "Orthopedics"),
    ("Dr. Rajiv Gupta",      "Orthopedics"),
    ("Dr. Sunita Verma",     "General"),
    ("Dr. Manoj Singh",      "General"),
    ("Dr. Deepa Rao",        "General"),
    ("Dr. Harish Bhat",      "Pediatrics"),
    ("Dr. Leela Pillai",     "Pediatrics"),
    ("Dr. Sanjay Desai",     "Pediatrics"),
]

TREATMENT_NAMES = {
    "Dermatology": ["Acne Treatment","Skin Biopsy","Chemical Peel","Laser Therapy","Patch Test"],
    "Cardiology":  ["ECG","Echocardiogram","Stress Test","Holter Monitoring","Angioplasty"],
    "Orthopedics": ["X-Ray","MRI Scan","Physiotherapy","Joint Injection","Fracture Casting"],
    "General":     ["Blood Test","Urine Analysis","Vaccination","General Checkup","Prescription Review"],
    "Pediatrics":  ["Vaccination","Growth Assessment","Nutrition Counselling","Allergy Test","Wellness Check"],
}

APPOINTMENT_STATUSES = ["Scheduled", "Completed", "Cancelled", "No-Show"]
INVOICE_STATUSES     = ["Paid", "Pending", "Overdue"]

APPOINTMENT_NOTES = [
    "Follow-up required", "Patient reports improvement", "Medication adjusted",
    "Referred to specialist", None, None, None, "New patient – full workup",
    "Chronic condition management", "Routine checkup",
]


def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def random_dob() -> date:
    today = date.today()
    return random_date(date(1950, 1, 1), date(today.year - 5, 12, 31))


def maybe(value, prob=0.15):
    """Return None with probability `prob`, else return value."""
    return None if random.random() < prob else value


def main():
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    for tbl in ("invoices","treatments","appointments","doctors","patients"):
        cur.execute(f"DROP TABLE IF EXISTS {tbl}")
    conn.executescript(SCHEMA_SQL)
    conn.commit()

    today = date.today()
    year_ago = today - timedelta(days=365)

    
    for name, spec in DOCTOR_NAMES:
        dept  = SPECIALIZATIONS[spec]
        phone = maybe(f"+91-{random.randint(70000,99999)}{random.randint(10000,99999)}")
        cur.execute(
            "INSERT INTO doctors (name, specialization, department, phone) VALUES (?,?,?,?)",
            (name, spec, dept, phone)
        )
    conn.commit()

    cur.execute("SELECT id, specialization FROM doctors")
    doctors = cur.fetchall()           


    city_weights = [20,18,16,12,10,8,6,4,3,3]
    cities_pool  = random.choices(CITIES, weights=city_weights, k=200)

    for i in range(200):
        fn  = random.choice(FIRST_NAMES)
        ln  = random.choice(LAST_NAMES)
        dob = random_dob()
        gender = random.choice(["M","F"])
        city   = cities_pool[i]
        reg    = random_date(year_ago, today)
        email  = maybe(f"{fn.lower()}.{ln.lower()}{random.randint(1,99)}@example.com")
        phone  = maybe(f"+91-{random.randint(70000,99999)}{random.randint(10000,99999)}")
        cur.execute(
            "INSERT INTO patients (first_name,last_name,email,phone,date_of_birth,gender,city,registered_date) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (fn, ln, email, phone, dob.isoformat(), gender, city, reg.isoformat())
        )
    conn.commit()

    cur.execute("SELECT id FROM patients")
    patient_ids = [r[0] for r in cur.fetchall()]

    heavy_users = random.sample(patient_ids, 30)

    doc_weights = [15,12,10,14,13,11,9,8,9,7,6,5,8,7,6]
    appt_rows   = []

    for _ in range(500):
        if random.random() < 0.45:
            pid = random.choice(heavy_users)
        else:
            pid = random.choice(patient_ids)

        doc_id, spec = random.choices(doctors, weights=doc_weights, k=1)[0]

        appt_date = datetime(year_ago.year, year_ago.month, year_ago.day) + \
                    timedelta(
                        days=random.randint(0, 365),
                        hours=random.randint(8, 17),
                        minutes=random.choice([0, 15, 30, 45])
                    )

        status = random.choices(
            APPOINTMENT_STATUSES,
            weights=[10, 60, 20, 10]
        )[0]
        note = maybe(random.choice(APPOINTMENT_NOTES), prob=0.4)

        appt_rows.append((pid, doc_id, appt_date.strftime("%Y-%m-%d %H:%M:%S"), status, note, spec))

    cur.executemany(
        "INSERT INTO appointments (patient_id,doctor_id,appointment_date,status,notes) VALUES (?,?,?,?,?)",
        [r[:5] for r in appt_rows]
    )
    conn.commit()

    cur.execute(
        "SELECT a.id, d.specialization FROM appointments a "
        "JOIN doctors d ON d.id = a.doctor_id WHERE a.status = 'Completed'"
    )
    completed = cur.fetchall()

    treatment_pool = random.sample(completed, min(350, len(completed)))
    for appt_id, spec in treatment_pool:
        tname    = random.choice(TREATMENT_NAMES.get(spec, ["General Checkup"]))
        cost     = round(random.uniform(50, 5000), 2)
        duration = random.choice([15, 20, 30, 45, 60, 90, 120])
        cur.execute(
            "INSERT INTO treatments (appointment_id, treatment_name, cost, duration_minutes) VALUES (?,?,?,?)",
            (appt_id, tname, cost, duration)
        )
    conn.commit()

    inv_patients = random.choices(patient_ids, k=300)
    for pid in inv_patients:
        inv_date     = random_date(year_ago, today)
        total        = round(random.uniform(200, 15000), 2)
        inv_status   = random.choices(INVOICE_STATUSES, weights=[55, 30, 15])[0]
        if inv_status == "Paid":
            paid = total
        elif inv_status == "Pending":
            paid = round(random.uniform(0, total * 0.5), 2)
        else:  # Overdue
            paid = round(random.uniform(0, total * 0.3), 2)
        cur.execute(
            "INSERT INTO invoices (patient_id, invoice_date, total_amount, paid_amount, status) VALUES (?,?,?,?,?)",
            (pid, inv_date.isoformat(), total, paid, inv_status)
        )
    conn.commit()

    stats = {}
    for tbl in ("patients","doctors","appointments","treatments","invoices"):
        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        stats[tbl] = cur.fetchone()[0]

    conn.close()
    print("✅ clinic.db created successfully!")
    print(f"   Created {stats['patients']} patients, {stats['doctors']} doctors, "
          f"{stats['appointments']} appointments, {stats['treatments']} treatments, "
          f"{stats['invoices']} invoices")


if __name__ == "__main__":
    main()
