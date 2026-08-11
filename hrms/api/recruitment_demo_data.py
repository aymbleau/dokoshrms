"""
Script de génération de données de démo pour le pipeline de recrutement.

 Il réutilise un sous-ensemble des candidatures réelles déjà présentes en base avec le statut "Open",
et les fait progresser dans le pipeline (Interview / Job Offer /
Employee Onboarding / Employee).

Le script est idempotent : il retient dans le cache Frappe la liste des
candidatures qu'il a modifiées, et les réinitialise (statut -> Open,
suppression des documents créés) avant de rejouer le scénario.

Usage (bench console) :
    from your_app.path.to.this_module import create_recruitment_demo_data
    create_recruitment_demo_data()

Pour tout remettre à zéro sans rejouer le scénario :
    from your_app.path.to.this_module import reset_recruitment_demo_data
    reset_recruitment_demo_data()
"""

import frappe
from frappe.utils import add_days, nowdate

CACHE_KEY = "recruitment_demo_pipeline_applicants"


# ======================================================================
# Reset / idempotence
# ======================================================================

def reset_recruitment_demo_data():
    """
    Undo everything the demo script did:
    - delete Interviews / Job Offers / Employee Onboardings / Employees
      linked to the applicants the script touched
    - restore those applicants' status to "Open"
    - clear the tracking cache
    """

    frappe.set_user("Administrator")

    applicant_names = frappe.cache().get_value(CACHE_KEY) or []

    if not applicant_names:
        print("Aucune donnée de démo à réinitialiser (cache vide).")
        return

    for doctype in ("Interview", "Job Offer", "Employee Onboarding"):
        names = frappe.get_all(
            doctype,
            filters={"job_applicant": ["in", applicant_names]},
            pluck="name",
        )
        for name in names:
            frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)

    employees = frappe.get_all(
        "Employee",
        filters={"job_applicant": ["in", applicant_names]},
        pluck="name",
    )
    for name in employees:
        frappe.delete_doc("Employee", name, force=True, ignore_permissions=True)

    for name in applicant_names:
        if frappe.db.exists("Job Applicant", name):
            frappe.db.set_value("Job Applicant", name, "status", "Open")

    frappe.db.commit()
    frappe.cache().delete_value(CACHE_KEY)

    print(f"Réinitialisation terminée : {len(applicant_names)} candidature(s) remise(s) à 'Open'.")


def _remember(applicant_name, touched):
    touched.append(applicant_name)


def _save_cache(touched):
    frappe.cache().set_value(CACHE_KEY, touched)


# ======================================================================
# Sélection de candidatures existantes
# ======================================================================

def _pick_open_applicants(count, exclude=None):
    """
    Fetch `count` existing Job Applicants with status = Open,
    excluding names already picked in this run.

    Requires job_title (Job Opening) to be set, since Interview / Job
    Offer creation needs it.
    """

    exclude = exclude or []

    filters = {
        "status": "Open",
        "job_title": ["is", "set"],
    }
    if exclude:
        filters["name"] = ["not in", exclude]

    applicants = frappe.get_all(
        "Job Applicant",
        filters=filters,
        fields=["name", "applicant_name", "job_title", "designation", "email_id"],
        order_by="creation asc",
        limit_page_length=count,
    )

    if len(applicants) < count:
        frappe.throw(
            f"Pas assez de candidatures 'Open' disponibles avec job_title renseigné "
            f"({len(applicants)} trouvée(s), {count} nécessaire(s)). "
            "Vérifiez le pool de 260 candidatures ou réduisez le nombre de scénarios."
        )

    return applicants


def _get_interview_type():
    interview_type = frappe.get_all(
        "Interview Type",
        fields=["name"],
        order_by="name asc",
        limit_page_length=1,
    )

    if not interview_type:
        frappe.throw(
            "Aucun Interview Type trouvé. "
            "Créez au moins un Interview Type avant de lancer le script."
        )

    return interview_type[0].name


# ======================================================================
# Création de documents liés
# ======================================================================

def _set_status(applicant_name, status):
    frappe.db.set_value("Job Applicant", applicant_name, "status", status)


def _create_interview(
    applicant,
    interview_type,
    status,
    days_from_now=1,
    from_time="09:00:00",
    to_time="10:00:00",
):
    doc = frappe.get_doc(
        {
            "doctype": "Interview",
            "interview_type": interview_type,
            "job_applicant": applicant.name,
            "job_opening": applicant.job_title,
            "designation": applicant.designation,
            "status": status,
            "scheduled_on": add_days(nowdate(), days_from_now),
            "from_time": from_time,
            "to_time": to_time,
        }
    )
    doc.insert(ignore_permissions=True)
    return doc


def _create_offer(applicant, status=None):
    """Create a Job Offer. `status` is optional (defaults to doctype default)."""

    company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
        "Global Defaults", "default_company"
    )

    values = {
        "doctype": "Job Offer",
        "job_applicant": applicant.name,
        "offer_date": nowdate(),
    }

    if company:
        values["company"] = company

    if status:
        values["status"] = status

    doc = frappe.get_doc(values)
    doc.insert(ignore_permissions=True)
    return doc


def _create_employee(applicant):
    existing = frappe.db.get_value(
        "Employee",
        {"job_applicant": applicant.name},
        ["name"],
        as_dict=True,
    )
    if existing:
        return frappe.get_doc("Employee", existing.name)

    company = frappe.db.get_value("Company", {}, "name", order_by="creation asc")
    if not company:
        frappe.throw("Aucune Company trouvée. Impossible de créer un Employee de démo.")

    gender = frappe.db.get_value("Gender", {}, "name", order_by="creation asc")
    if not gender:
        frappe.throw("Aucun Gender trouvé. Impossible de créer un Employee de démo.")

    employee_name = applicant.applicant_name or "Demo Employee"
    first_name = employee_name.split(" ")[0]

    employee = frappe.get_doc(
        {
            "doctype": "Employee",
            "naming_series": "HR-EMP-",
            "first_name": first_name,
            "employee_name": employee_name,
            "gender": gender,
            "date_of_birth": "1995-05-15",
            "date_of_joining": frappe.utils.today(),
            "status": "Active",
            "company": company,
            "job_applicant": applicant.name,
        }
    )

    if applicant.email_id:
        employee.personal_email = applicant.email_id

    employee.insert(ignore_permissions=True)
    return employee


def _create_onboarding(applicant, employee, job_offer, status="In Process"):
    existing = frappe.db.get_value(
        "Employee Onboarding",
        {"job_applicant": applicant.name, "employee": employee.name},
        "name",
    )
    if existing:
        return frappe.get_doc("Employee Onboarding", existing)

    company = employee.company or frappe.db.get_value(
        "Company", {}, "name", order_by="creation asc"
    )
    if not company:
        frappe.throw("Aucune Company trouvée. Impossible de créer l'Employee Onboarding.")

    date_of_joining = employee.date_of_joining or frappe.utils.today()
    boarding_begins_on = add_days(date_of_joining, -7)

    onboarding = frappe.get_doc(
        {
            "doctype": "Employee Onboarding",
            "job_applicant": applicant.name,
            "job_offer": job_offer.name,
            "company": company,
            "employee": employee.name,
            "employee_name": employee.employee_name,
            "date_of_joining": date_of_joining,
            "boarding_begins_on": boarding_begins_on,
            "boarding_status": status,
        }
    )
    onboarding.insert(ignore_permissions=True)
    return onboarding


# ======================================================================
# Scénario principal
# ======================================================================

def create_recruitment_demo_data():
    """
    Fait progresser un sous-ensemble de candidatures 'Open' existantes
    à travers les différentes étapes du pipeline de recrutement, pour
    obtenir un jeu de données couvrant toutes les colonnes du Kanban.

    Réexécutable : réinitialise d'abord tout ce qu'un run précédent
    avait modifié.
    """

    frappe.flags.in_test = True
    frappe.set_user("Administrator")

    reset_recruitment_demo_data()

    interview_type = _get_interview_type()
    touched = []

    # Nombre de candidatures nécessaires par scénario
    scenarios = [
        "to_qualify_1",              # Open, laissé tel quel
        "to_qualify_2",              # Open, laissé tel quel
        "interview_to_schedule",     # Shortlisted, aucun entretien
        "interview_cancelled_only",  # Shortlisted, entretien annulé
        "interview_pending",         # Shortlisted, Pending
        "interview_under_review",    # Shortlisted, Under Review
        "cleared_plus_pending",      # Shortlisted, Cleared + Pending
        "rejected_plus_pending",     # Shortlisted, Rejected + Pending
        "ready_for_offer",           # Shortlisted, tout Cleared
        "offer_sent",                # Shortlisted, Job Offer
        "accepted_no_onboarding",    # Accepted, pas d'onboarding
        "onboarding_in_progress",    # Accepted, onboarding In Process
        "onboarding_completed",      # Accepted, onboarding Completed
        "rejected",                  # Rejected
        "hold",                      # Hold
    ]

    applicants = _pick_open_applicants(len(scenarios))
    by_scenario = dict(zip(scenarios, applicants))

    def a(key):
        return by_scenario[key]

    # ------------------------------------------------------------
    # À qualifier — on ne touche pas au statut, juste tracké
    # ------------------------------------------------------------
    for key in ("to_qualify_1", "to_qualify_2"):
        _remember(a(key).name, touched)

    # ------------------------------------------------------------
    # Entretien à programmer
    # ------------------------------------------------------------
    ap = a("interview_to_schedule")
    _set_status(ap.name, "Shortlisted")
    _remember(ap.name, touched)

    ap = a("interview_cancelled_only")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Cancelled", days_from_now=-2)
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Entretiens en cours
    # ------------------------------------------------------------
    ap = a("interview_pending")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Pending", days_from_now=2)
    _remember(ap.name, touched)

    ap = a("interview_under_review")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Under Review", days_from_now=1)
    _remember(ap.name, touched)

    ap = a("cleared_plus_pending")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Cleared", days_from_now=-2)
    _create_interview(
        ap, interview_type, status="Pending", days_from_now=3,
        from_time="14:00:00", to_time="15:00:00",
    )
    _remember(ap.name, touched)

    # Cas important : un entretien Rejected ne doit PAS faire basculer
    # la candidature en Rejected tant qu'un autre entretien est actif.
    ap = a("rejected_plus_pending")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Rejected", days_from_now=-3)
    _create_interview(
        ap, interview_type, status="Pending", days_from_now=4,
        from_time="11:00:00", to_time="12:00:00",
    )
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Prêt pour offre
    # ------------------------------------------------------------
    ap = a("ready_for_offer")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Cleared", days_from_now=-4)
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Offre envoyée
    # ------------------------------------------------------------
    ap = a("offer_sent")
    _set_status(ap.name, "Shortlisted")
    _create_interview(ap, interview_type, status="Cleared", days_from_now=-5)
    _create_offer(ap)
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Accepted, pas encore d'onboarding
    # ------------------------------------------------------------
    ap = a("accepted_no_onboarding")
    _set_status(ap.name, "Accepted")
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Onboarding en cours
    # ------------------------------------------------------------
    ap = a("onboarding_in_progress")
    _set_status(ap.name, "Accepted")
    offer = _create_offer(ap, status="Accepted")
    employee = _create_employee(ap)
    _create_onboarding(ap, employee, offer, status="In Process")
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Onboarding terminé
    # ------------------------------------------------------------
    ap = a("onboarding_completed")
    _set_status(ap.name, "Accepted")
    offer = _create_offer(ap, status="Accepted")
    employee = _create_employee(ap)
    _create_onboarding(ap, employee, offer, status="Completed")
    _remember(ap.name, touched)

    # ------------------------------------------------------------
    # Refusée / En attente
    # ------------------------------------------------------------
    ap = a("rejected")
    _set_status(ap.name, "Rejected")
    _remember(ap.name, touched)

    ap = a("hold")
    _set_status(ap.name, "Hold")
    _remember(ap.name, touched)

    _save_cache(touched)
    frappe.db.commit()

    print("")
    print("=" * 70)
    print("PIPELINE DE RECRUTEMENT — DONNÉES DE DÉMO PRÊTES")
    print("=" * 70)
    for key in scenarios:
        ap = by_scenario[key]
        print(f"  {key:28s} -> {ap.name} ({ap.applicant_name})")
    print("")
    print(f"Total candidatures touchées : {len(touched)}")
    print("Pour tout réinitialiser : reset_recruitment_demo_data()")
    print("=" * 70)