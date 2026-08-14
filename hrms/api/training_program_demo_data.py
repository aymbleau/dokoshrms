import frappe

# =========================================================
# CONFIGURATION
# =========================================================
#
# Ce script crée les Training Program de démo. Il doit être exécuté
# AVANT formation_demo_data.py, qui suppose que ces programmes
# existent déjà (il ne fait qu'y associer des Training Event /
# Training Request, il n'en crée aucun).
#
# Idempotent : réexécutable sans créer de doublons. Si un programme
# existe déjà (même titre), il n'est pas retouché.

created_programs = 0
skipped_programs = 0

# =========================================================
# VALEURS RÉELLES DU DOCTYPE
# =========================================================

program_meta = frappe.get_meta("Training Program")
status_field = program_meta.get_field("status")


def get_options(field):
    if not field or not field.options:
        return []

    return [
        x.strip()
        for x in field.options.split("\n")
        if x.strip()
    ]


def option(options, preferred, fallback_index=0):
    for value in options:
        if value.lower() == preferred.lower():
            return value

    if len(options) > fallback_index:
        return options[fallback_index]

    return options[0] if options else None


statuses = get_options(status_field)
print("Statuts disponibles :", statuses)

# get_training_catalogue() ne retient que les programmes dont
# status == "Scheduled" : c'est donc la valeur qu'on veut ici.
scheduled = option(statuses, "Scheduled", 0)

# =========================================================
# ENTREPRISE
# =========================================================

company = None

if frappe.db.exists("Company", "Dokompany"):
    company = "Dokompany"
else:
    fallback_companies = frappe.get_all(
        "Company",
        fields=["name"],
        limit_page_length=1,
    )

    if fallback_companies:
        company = fallback_companies[0]["name"]

if not company:
    frappe.throw(
        "Aucune Company trouvée en base. Impossible de créer les "
        "Training Program (le champ `company` est requis)."
    )

print(f"Company utilisée : {company}")

# =========================================================
# DONNÉES DE DÉMO — TRAINING PROGRAMS
# =========================================================
#
# Titres et descriptions repris tels quels de get_training_programs()
# (le générateur d'origine). Formateur/e-mail/fournisseur repris à
# l'identique de ce qui existait avant le nettoyage de la base, pour
# retomber sur une démo cohérente avec ce que tu avais déjà vu.

training_programs = [
    {
        "training_program": "Maîtrise des Technologies Émergentes pour Développeurs",
        "description": (
            "Ce programme est conçu pour les développeurs souhaitant se "
            "familiariser avec les technologies émergentes telles que "
            "l'intelligence artificielle, le machine learning, et le "
            "développement blockchain. Les participants apprendront à "
            "intégrer ces technologies dans leurs projets existants et à "
            "développer de nouvelles applications innovantes. Le programme "
            "inclut des ateliers pratiques, des études de cas et des "
            "sessions de mentorat avec des experts du domaine."
        ),
        "trainer_name": "Caroline Lemaire de la Bailly",
        "trainer_email": "ollivierantoine@ifrance.com",
        "supplier": "Weatherill's",
    },
    {
        "training_program": "Développement Full-Stack Avancé",
        "description": (
            "Ce programme approfondit les compétences des développeurs en "
            "développement full-stack, couvrant à la fois le front-end et "
            "le back-end. Les participants exploreront les frameworks "
            "modernes, les meilleures pratiques de développement et les "
            "techniques de déploiement. Le programme comprend des projets "
            "pratiques et des sessions de codage en direct pour renforcer "
            "les compétences techniques."
        ),
        "trainer_name": "Théodore Dumas de la Legendre",
        "trainer_email": "ggallet@alves.org",
        "supplier": "Richman Brothers",
    },
    {
        "training_program": "Sécurité et Développement Sécurisé",
        "description": (
            "Ce programme se concentre sur les pratiques de développement "
            "sécurisé et les techniques de protection des applications "
            "contre les cybermenaces. Les participants apprendront à "
            "identifier les vulnérabilités, à implémenter des mesures de "
            "sécurité et à effectuer des tests de pénétration. Le "
            "programme inclut des simulations d'attaques et des études de "
            "cas réelles pour une compréhension pratique."
        ),
        "trainer_name": "Gilbert Guyon",
        "trainer_email": "caroline45@club-internet.fr",
        "supplier": "The Great Train Stores",
    },
    {
        "training_program": "Stratégies Avancées de Vente et Négociation",
        "description": (
            "Destiné aux commerciaux, ce programme se concentre sur les "
            "techniques avancées de vente et de négociation. Les "
            "participants apprendront à analyser les besoins des clients, "
            "à élaborer des stratégies de vente personnalisées et à "
            "négocier efficacement. Le programme comprend des simulations "
            "de vente, des études de cas réelles et des sessions de "
            "coaching individuel pour améliorer les compétences en "
            "communication et en persuasion."
        ),
        "trainer_name": "Eugène Georges",
        "trainer_email": "arnaude63@ferrand.org",
        "supplier": "TheBottomHalf",
    },
    {
        "training_program": "Marketing Digital et Vente en Ligne",
        "description": (
            "Ce programme explore les stratégies de marketing digital et "
            "les techniques de vente en ligne. Les participants "
            "découvriront comment utiliser les réseaux sociaux, le SEO, et "
            "les campagnes publicitaires pour attirer et convertir des "
            "clients. Le programme inclut des ateliers pratiques et des "
            "analyses de campagnes réussies pour une application "
            "immédiate des connaissances acquises."
        ),
        "trainer_name": "Pauline Thierry",
        "trainer_email": "sylvieguillot@gmail.com",
        "supplier": "Maxi-Tech",
    },
    {
        "training_program": "Gestion de la Relation Client (CRM)",
        "description": (
            "Ce programme se concentre sur l'utilisation des systèmes CRM "
            "pour améliorer la gestion de la relation client. Les "
            "participants apprendront à utiliser les outils CRM pour "
            "suivre les interactions clients, analyser les données et "
            "optimiser les processus de vente. Le programme comprend des "
            "études de cas et des sessions pratiques sur les principaux "
            "logiciels CRM du marché."
        ),
        "trainer_name": "Marianne Aubert",
        "trainer_email": "martine46@yahoo.fr",
        "supplier": "Big A Auto Parts",
    },
]

# =========================================================
# CRÉATION DES TRAINING PROGRAMS
# =========================================================

for program in training_programs:

    if frappe.db.exists(
        "Training Program",
        {"training_program": program["training_program"]},
    ):
        print(f"SKIP PROGRAM → {program['training_program']}")
        skipped_programs += 1
        continue

    doc = frappe.new_doc("Training Program")

    doc.training_program = program["training_program"]
    doc.description = program["description"]
    doc.status = scheduled
    doc.company = company
    doc.trainer_name = program["trainer_name"]
    doc.trainer_email = program["trainer_email"]
    doc.supplier = program["supplier"]

    doc.insert(ignore_permissions=True)

    created_programs += 1

    print(f"CREATED PROGRAM → {doc.name}")

# =========================================================
# COMMIT
# =========================================================

frappe.db.commit()

# =========================================================
# RÉSUMÉ
# =========================================================

print()
print("========================================")
print("TRAINING PROGRAMS")
print("========================================")
print(f"Créés   : {created_programs}")
print(f"Ignorés : {skipped_programs}")
print("========================================")