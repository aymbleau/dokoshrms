// HR Configuration Center — first perimeter.
// Each category reuses EXISTING HRMS config masters (already allow-listed in
// hrms/api/security_utils.py `_AREA_FORM_DOCTYPES`, editable via ConfigMasterList
// + ResourceFormDialog) and HR Settings (single, allow-listed in
// `_AREA_SINGLE_DOCTYPES`, editable via get/save_single_settings). No new backend.
import {
	Calendar,
	Briefcase,
	Rocket,
	GraduationCap,
	ClipboardCheck,
	FileText,
	Receipt,
	ShieldCheck,
} from "lucide-vue-next";

export const configCategories = [
	{
		key: "leaves",
		label: __("Congés"),
		icon: Calendar,
		title: __("Congés"),
		description: __(
			"Types de congés, périodes d'acquisition, politiques d'allocation et jours bloqués.",
		),
		sections: [
			{
				key: "leave-type",
				label: __("Types de congés"),
				description: __("Définit chaque type de congé (annual, maladie, RTT…) et ses règles."),
				kind: "config-master",
				doctype: "Leave Type",
			},
			{
				key: "leave-period",
				label: __("Périodes de congés"),
				description: __("Les fenêtres de dates sur lesquelles les congés sont comptabilisés."),
				kind: "config-master",
				doctype: "Leave Period",
			},
			{
				key: "leave-policy",
				label: __("Politiques de congés"),
				description: __("Associe types de congés, périodes et droits d'allocation."),
				kind: "config-master",
				doctype: "Leave Policy",
			},
			{
				key: "leave-block-list",
				label: __("Jours bloqués"),
				description: __("Dates pendant lesquelles certains types de congés sont interdits."),
				kind: "config-master",
				doctype: "Leave Block List",
			},
		],
	},
	{
		key: "expenses",
		label: __("Dépenses"),
		icon: Receipt,
		title: __("Dépenses"),
		description: __(
			"Pour chaque société, associez un compte de charge et un modèle de taxes aux types de dépenses.",
		),
		sections: [
			{
				key: "expense-claim-type",
				label: __("Types de dépenses"),
				description: __(
					"Catégories de dépenses et modèles de taxes associés à chaque entreprise.",
				),
				kind: "config-master",
				doctype: "Expense Claim Type",
				showExpenseTaxes: true,
				childTableLabels: {
					accounts: __("Comptabilité et taxes par société"),
				},
				childFieldLabels: {
					company: __("Société"),
					default_account: __("Compte de charge par défaut"),
					tax_template: __("Modèle de taxes"),
				},
				childFieldFilters: {
					default_account: (row, parent) => ({
						is_group: 0,
						root_type: parent.deferred_expense_account ? "Asset" : "Expense",
						company: row.company,
					}),
					tax_template: (row) => ({ company: row.company }),
				},
				childFieldSearchMethods: {
					tax_template: "hrms.api.dokosrh.search_expense_claim_tax_templates",
				},
			},
		],
	},
	{
		key: "contracts",
		label: __("Contrats"),
		icon: Briefcase,
		title: __("Contrats"),
		description: __("Contrats d'emploi, types de contrats et catégories d'emploi."),
		sections: [
			{
				key: "employment-contract",
				label: __("Contrats d'emploi"),
				description: __("Modèles de contrats définissant termes et conditions."),
				kind: "config-master",
				doctype: "Employment Contract",
			},
			{
				key: "employment-contract-type",
				label: __("Types de contrats"),
				description: __("Catégories de contrats (CDI, CDD, prestation…)."),
				kind: "config-master",
				doctype: "Employment Contract Type",
			},
			{
				key: "employment-type",
				label: __("Catégories d'emploi"),
				description: __("Temps plein, temps partiel, etc."),
				kind: "config-master",
				doctype: "Employment Type",
			},
		],
	},
	{
		key: "onboarding",
		label: __("Onboarding"),
		icon: Rocket,
		title: __("Onboarding & départs"),
		description: __("Modèles de parcours d'accueil, de départ et catégories de réclamations."),
		sections: [
			{
				key: "onboarding-template",
				label: __("Modèles d'onboarding"),
				description: __("Listes de tâches déroulées à l'arrivée d'un nouvel employé."),
				kind: "config-master",
				doctype: "Employee Onboarding Template",
			},
			{
				key: "separation-template",
				label: __("Modèles de départ"),
				description: __("Listes de tâches déroulées lors d'une séparation."),
				kind: "config-master",
				doctype: "Employee Separation Template",
			},
			{
				key: "grievance-type",
				label: __("Types de réclamations"),
				description: __("Catégories de réclamations employés (harcèlement, salaire…)."),
				kind: "config-master",
				doctype: "Grievance Type",
			},
		],
	},
	{
		key: "training",
		label: __("Formation"),
		icon: GraduationCap,
		title: __("Formation"),
		description: __("Catalogue des programmes de formation proposés aux employés."),
		sections: [
			{
				key: "training-program",
				label: __("Programmes de formation"),
				description: __("Thèmes, objectifs et coûts des formations du catalogue."),
				kind: "config-master",
				doctype: "Training Program",
			},
		],
	},
	{
		key: "appraisal",
		label: __("Évaluation"),
		icon: ClipboardCheck,
		title: __("Évaluation"),
		description: __("Modèles d'entretiens annuels, cycles, objectifs et critères de feedback."),
		sections: [
			{
				key: "appraisal-template",
				label: __("Modèles d'évaluation"),
				description: __("Formulaires réutilisables avec objectifs et KRA."),
				kind: "config-master",
				doctype: "Appraisal Template",
			},
			{
				key: "appraisal-cycle",
				label: __("Cycles d'évaluation"),
				description: __("Périodes de revue et population des évalués."),
				kind: "config-master",
				doctype: "Appraisal Cycle",
			},
			{
				key: "kra",
				label: __("Objectifs (KRA)"),
				description: __("Résultats clés pouvant être attribués aux évaluations."),
				kind: "config-master",
				doctype: "KRA",
			},
			{
				key: "feedback-criteria",
				label: __("Critères de feedback"),
				description: __("Critères de notation pour le feedback 360°."),
				kind: "config-master",
				doctype: "Employee Feedback Criteria",
			},
		],
	},
	{
		key: "documents",
		label: __("Documents"),
		icon: FileText,
		title: __("Documents"),
		description: __("Types de documents employés et documents d'identité."),
		sections: [
			{
				key: "employee-document-type",
				label: __("Types de documents employés"),
				description: __("Catégories de pièces du dossier employé (contrat, diplôme…)."),
				kind: "config-master",
				doctype: "Employee Document Type",
			},
			{
				key: "id-document-type",
				label: __("Documents d'identité"),
				description: __("Pièces d'identité (passeport, CNI…)."),
				kind: "config-master",
				doctype: "Identification Document Type",
			},
		],
	},
	{
		key: "approvals",
		label: __("Approbations"),
		icon: ShieldCheck,
		title: __("Approbations"),
		description: __(
			"Règles d'approbation des congés et dépenses, notifications et demandes rétroactives.",
		),
		sections: [
			{
				key: "hr-settings-approvals",
				label: __("Paramètres d'approbation"),
				description: __(
					"Valeurs issues de HR Settings appliquées aux flux d'approbation.",
				),
				kind: "single",
				doctype: "HR Settings",
				fields: [
					"leave_approver_mandatory_in_leave_application",
					"leave_approval_notification_template",
					"send_leave_notification",
					"restrict_backdated_leave_application",
					"auto_leave_encashment",
					"expense_approver_mandatory_in_expense_claim",
					"prevent_self_leave_approval",
					"prevent_self_expense_approval",
					"check_vacancies",
				],
			},
		],
	},
];