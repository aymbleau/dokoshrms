import frappe
from datetime import datetime, timedelta

# =========================================================
# CONFIGURATION
# =========================================================

created_events = 0
skipped_events = 0

created_requests = 0
skipped_requests = 0

# =========================================================
# RÉCUPÉRATION DES VALEURS RÉELLES DU DOCTYPE
# =========================================================

event_meta = frappe.get_meta("Training Event")

level_field = event_meta.get_field("level")
type_field = event_meta.get_field("type")
delivery_field = event_meta.get_field("delivery_mode")
status_field = event_meta.get_field("event_status")


def get_options(field):
    if not field or not field.options:
        return []

    return [
        x.strip()
        for x in field.options.split("\n")
        if x.strip()
    ]


levels = get_options(level_field)
types = get_options(type_field)
delivery_modes = get_options(delivery_field)
statuses = get_options(status_field)

print("Niveaux disponibles :", levels)
print("Types disponibles :", types)
print("Modes disponibles :", delivery_modes)
print("Statuts disponibles :", statuses)

# =========================================================
# VALEURS SÛRES
# =========================================================


def option(options, preferred, fallback_index=0):
    """
    Cherche une valeur correspondant à preferred.
    Sinon utilise une valeur réellement présente dans le DocType.
    """

    for value in options:
        if value.lower() == preferred.lower():
            return value

    if len(options) > fallback_index:
        return options[fallback_index]

    return options[0] if options else None


scheduled = option(statuses, "Scheduled", 0)
completed = option(statuses, "Completed", 1)
cancelled = option(statuses, "Cancelled", 2)

beginner = option(levels, "Débutant", 0)
intermediate = option(levels, "Intermédiaire", 1)
advanced = option(levels, "Avancé", 2)

seminar = option(types, "Seminar", 0)
workshop = option(types, "Workshop", 1)

onsite = option(delivery_modes, "On-site", 0)
online = option(delivery_modes, "Online", 1)

# =========================================================
# EMPLOYÉS
# =========================================================

employees = frappe.get_all(
    "Employee",
    fields=[
        "name",
        "employee_name",
        "department",
        "company",
    ],
    filters={
        "status": "Active",
    },
    limit_page_length=12,
)

if not employees:
    frappe.throw("Aucun Employee actif trouvé.")

print(f"Employés disponibles : {len(employees)}")

# =========================================================
# PROGRAMMES
# =========================================================

programs = frappe.get_all(
    "Training Program",
    fields=["name"],
    limit_page_length=20,
)

if not programs:
    frappe.throw("Aucun Training Program trouvé.")

program_names = [p["name"] for p in programs]

print(f"Programmes disponibles : {len(program_names)}")

# =========================================================
# DONNÉES DE DÉMO — TRAINING EVENTS
# =========================================================

today = datetime.now()

events = [
    {
        "event_name": "Leadership & Management",
        "program": program_names[0],
        "days": -20,
        "status": completed,
        "location": "Siège",
        "delivery": onsite,
        "type": seminar,
        "level": advanced,
        "certificate": 1,
        "trainer": "Sophie Martin",
        "email": "sophie.martin@example.com",
        "intro": (
            "Formation destinée aux managers afin de développer "
            "les compétences de leadership, de communication et "
            "de gestion d'équipe."
        ),
    },
    {
        "event_name": "Communication professionnelle",
        "program": program_names[1 % len(program_names)],
        "days": -7,
        "status": completed,
        "location": "Salle Rhône",
        "delivery": onsite,
        "type": workshop,
        "level": intermediate,
        "certificate": 1,
        "trainer": "Thomas Bernard",
        "email": "thomas.bernard@example.com",
        "intro": (
            "Atelier pratique autour de la communication "
            "professionnelle et de la prise de parole."
        ),
    },
    {
        "event_name": "Sécurité informatique",
        "program": program_names[2 % len(program_names)],
        "days": 3,
        "status": scheduled,
        "location": "Siège",
        "delivery": onsite,
        "type": seminar,
        "level": intermediate,
        "certificate": 1,
        "trainer": "Marc Dupont",
        "email": "marc.dupont@example.com",
        "intro": (
            "Formation consacrée aux bonnes pratiques de sécurité "
            "informatique et à la protection des données."
        ),
    },
    {
        "event_name": "Excel & Analyse de données",
        "program": program_names[3 % len(program_names)],
        "days": 10,
        "status": scheduled,
        "location": "Salle Isère",
        "delivery": onsite,
        "type": workshop,
        "level": beginner,
        "certificate": 0,
        "trainer": "Claire Robert",
        "email": "claire.robert@example.com",
        "intro": (
            "Initiation à Excel et à l'analyse de données pour "
            "améliorer l'autonomie des équipes."
        ),
    },
    {
        "event_name": "Management à distance",
        "program": program_names[4 % len(program_names)],
        "days": 18,
        "status": scheduled,
        "location": "Visioconférence",
        "delivery": online,
        "type": workshop,
        "level": intermediate,
        "certificate": 1,
        "trainer": "Julie Moreau",
        "email": "julie.moreau@example.com",
        "intro": (
            "Formation dédiée aux méthodes permettant de manager "
            "efficacement des équipes à distance."
        ),
    },
    {
        "event_name": "Prise de parole en public",
        "program": program_names[5 % len(program_names)],
        "days": 30,
        "status": scheduled,
        "location": "Salle Rhône",
        "delivery": onsite,
        "type": workshop,
        "level": advanced,
        "certificate": 1,
        "trainer": "Antoine Leroy",
        "email": "antoine.leroy@example.com",
        "intro": (
            "Atelier pratique pour renforcer l'impact des "
            "présentations et la confiance lors des prises de parole."
        ),
    },
    {
        "event_name": "Gestion du temps",
        "program": program_names[0],
        "days": 40,
        "status": cancelled,
        "location": "Siège",
        "delivery": onsite,
        "type": seminar,
        "level": beginner,
        "certificate": 0,
        "trainer": "Paul Durand",
        "email": "paul.durand@example.com",
        "intro": (
            "Formation consacrée à l'organisation personnelle "
            "et à la gestion efficace des priorités."
        ),
    },
]

# =========================================================
# CRÉATION DES TRAINING EVENTS
# =========================================================

for event in events:

    # -----------------------------------------------------
    # Éviter les doublons
    # -----------------------------------------------------

    if frappe.db.exists(
        "Training Event",
        {
            "event_name": event["event_name"],
        },
    ):
        print(f"SKIP EVENT → {event['event_name']}")
        skipped_events += 1
        continue

    # -----------------------------------------------------
    # Dates
    # -----------------------------------------------------

    start_time = today + timedelta(days=event["days"])

    start_time = start_time.replace(
        hour=9,
        minute=0,
        second=0,
        microsecond=0,
    )

    end_time = start_time + timedelta(hours=8)

    # -----------------------------------------------------
    # Document
    # -----------------------------------------------------

    doc = frappe.new_doc("Training Event")

    doc.event_name = event["event_name"]
    doc.training_program = event["program"]

    doc.event_status = event["status"]

    doc.start_time = start_time
    doc.end_time = end_time

    doc.location = event["location"]
    doc.delivery_mode = event["delivery"]

    doc.type = event["type"]
    doc.level = event["level"]

    doc.has_certificate = event["certificate"]

    doc.trainer_name = event["trainer"]
    doc.trainer_email = event["email"]

    # Obligatoire dans ton installation
    doc.introduction = event["intro"]

    # -----------------------------------------------------
    # PARTICIPANTS
    # -----------------------------------------------------

    participant_count = min(len(employees), 5)

    for index in range(participant_count):

        employee = employees[index]

        if event["status"] == completed:

            statuses_participant = [
                "Completed",
                "Feedback Submitted",
                "Completed",
                "Feedback Submitted",
                "Completed",
            ]

            participant_status = statuses_participant[
                index % len(statuses_participant)
            ]

            attendance = "Present"

            if index == 4:
                attendance = "Absent"

        else:

            statuses_participant = [
                "Open",
                "Invited",
                "Invited",
                "Open",
                "Invited",
            ]

            participant_status = statuses_participant[
                index % len(statuses_participant)
            ]

            # Pour les formations futures, pas encore de présence
            attendance = None

        doc.append(
            "employees",
            {
                "employee": employee["name"],
                "employee_name": employee["employee_name"],
                "department": employee.get("department"),
                "status": participant_status,
                "attendance": attendance,
                "is_mandatory": 1 if index < 3 else 0,
            },
        )

    # -----------------------------------------------------
    # INSERTION
    # -----------------------------------------------------

    doc.insert(
        ignore_permissions=True,
    )

    created_events += 1

    print(
        f"CREATED EVENT → {event['event_name']} "
        f"| {event['status']} "
        f"| {event['level']} "
        f"| {participant_count} participants"
    )


# =========================================================
# TRAINING REQUESTS
# =========================================================

print()
print("========================================")
print("CRÉATION DES TRAINING REQUESTS")
print("========================================")

request_meta = frappe.get_meta("Training Request")

request_status_field = request_meta.get_field("status")
request_source_field = request_meta.get_field("source")
request_priority_field = request_meta.get_field("priority")

request_statuses = get_options(request_status_field)
request_sources = get_options(request_source_field)
request_priorities = get_options(request_priority_field)

print("Statuts demandes :", request_statuses)
print("Sources demandes :", request_sources)
print("Priorités demandes :", request_priorities)

# ---------------------------------------------------------
# Valeurs sûres
# ---------------------------------------------------------

request_open = option(request_statuses, "Open", 0)
request_approved = option(request_statuses, "Approved", 1)
request_rejected = option(request_statuses, "Rejected", 2)
request_planned = option(request_statuses, "Planned", 3)
request_completed = option(request_statuses, "Completed", 4)

source_employee = option(request_sources, "Employee", 0)
source_manager = option(request_sources, "Manager", 1)
source_appraisal = option(request_sources, "Appraisal", 2)

priority_low = option(request_priorities, "Low", 0)
priority_medium = option(request_priorities, "Medium", 1)
priority_high = option(request_priorities, "High", 2)

# =========================================================
# DONNÉES DE DEMANDE
# =========================================================

training_requests = [
    {
        "employee_index": 0,
        "program": program_names[0],
        "status": request_open,
        "priority": priority_high,
        "source": source_employee,
    },
    {
        "employee_index": 1,
        "program": program_names[1 % len(program_names)],
        "status": request_open,
        "priority": priority_medium,
        "source": source_manager,
    },
    {
        "employee_index": 2,
        "program": program_names[2 % len(program_names)],
        "status": request_approved,
        "priority": priority_high,
        "source": source_appraisal,
    },
    {
        "employee_index": 3,
        "program": program_names[3 % len(program_names)],
        "status": request_planned,
        "priority": priority_medium,
        "source": source_manager,
    },
    {
        "employee_index": 4,
        "program": program_names[4 % len(program_names)],
        "status": request_completed,
        "priority": priority_low,
        "source": source_employee,
    },
    {
        "employee_index": 5,
        "program": program_names[5 % len(program_names)],
        "status": request_rejected,
        "priority": priority_low,
        "source": source_manager,
    },
]

# =========================================================
# CRÉATION DES TRAINING REQUESTS
# =========================================================

for item in training_requests:

    employee = employees[item["employee_index"]]

    # -----------------------------------------------------
    # Éviter les doublons
    # -----------------------------------------------------

    existing = frappe.db.exists(
        "Training Request",
        {
            "employee": employee["name"],
            "training_program": item["program"],
        },
    )

    if existing:
        print(
            f"SKIP REQUEST → "
            f"{employee['employee_name']} | "
            f"{item['program']}"
        )

        skipped_requests += 1
        continue

    # -----------------------------------------------------
    # Création
    # -----------------------------------------------------

    doc = frappe.new_doc("Training Request")

    doc.employee = employee["name"]
    doc.training_program = item["program"]

    doc.status = item["status"]
    doc.priority = item["priority"]
    doc.source = item["source"]

    # Ces champs existent dans ton installation
    doc.department = employee.get("department")
    doc.company = employee.get("company")

    # IMPORTANT :
    # On ne met PAS "Skill Gap" comme source.
    # Sinon HRMS exige obligatoirement linked_skill.

    if frappe.db.has_column("Training Request", "requested_by"):
        doc.requested_by = frappe.session.user

    if frappe.db.has_column("Training Request", "request_date"):
        doc.request_date = today.date()

    # -----------------------------------------------------
    # INSERTION
    # -----------------------------------------------------

    doc.insert(
        ignore_permissions=True,
    )

    created_requests += 1

    print(
        f"CREATED REQUEST → "
        f"{doc.name} | "
        f"{employee['employee_name']} | "
        f"{item['program']} | "
        f"{item['status']} | "
        f"{item['priority']} | "
        f"{item['source']}"
    )


# =========================================================
# COMMIT
# =========================================================

frappe.db.commit()

# =========================================================
# RÉSUMÉ
# =========================================================

print()
print("========================================")
print("DONNÉES DE FORMATION CRÉÉES")
print("========================================")
print(f"Training Events créés       : {created_events}")
print(f"Training Events ignorés     : {skipped_events}")
print(f"Training Requests créées    : {created_requests}")
print(f"Training Requests ignorées  : {skipped_requests}")
print("========================================")