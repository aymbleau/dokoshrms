// Sidebar navigation structure — single source of truth for all sidebar links,
// groups and sections.
//
// IMPORTANT: This file is imported eagerly by AppSidebar.vue, which is part of
// the main bundle. __() is only available after the translation plugin runs
// (app.use(translationPlugin)), so we export a *function* that is called at
// render time, not at module evaluation time.
//
// To add or remove a sidebar link: edit the matching items array below.
// To reorganise groups: move items between groups or sections.

// ---------------------------------------------------------------------------
// Exported — call at render time, not at import time.
// ---------------------------------------------------------------------------

import { session } from "@/data/session";

export function getSidebarSections() {
// Self-service
	const selfServiceGroup = {
		label: __("My Space"),
		icon: "lucide-user",
		storageKey: "my-space",
		routePrefixes: ["/leave", "/expenses", "/documents", "/my-training"],
		items: [
			{ route: { name: "MyLeave" }, label: __("My Leave") },
			{ route: { name: "MyExpenses" }, label: __("My Expenses") },
			{ route: { name: "MyDocuments" }, label: __("My Documents") },
			{ route: { name: "MyTraining" }, label: __("My Training") },
		],
	};

	// Team — visible only to users with explicit Manager role
	const teamSection = {
		section: true,
		label: __("Team"),
		icon: "lucide-users",
		storageKey: "team",
		visible: (session) => session.isManager,
		groups: [
			{
				routePrefixes: ["/manager", "/roster", "/directory"],
				items: [
					{ route: { name: "ManagerDashboard" }, label: __("Manager Dashboard"), icon: "lucide-layout-dashboard" },
{ route: { name: "ManagerPlanning" }, label: __("Team Planning"), icon: "lucide-calendar" },
				// Gestion des notes de frais de l'équipe (visible uniquement aux Managers)
				{
					route: { name: "ManagerExpenses" },
					label: __("Expenses"),
					icon: "lucide-credit-card",
				},
				{ route: { name: "Directory" }, label: __("Directory") },
				],
			},
		],
	};

	// People (standalone link: internal navigation via the right-side sidebar)
	const peopleLink = {
		route: { name: "People", params: { tab: "employees" } },
		label: __("People"),
		icon: "lucide-users-round",
	};

	// Recruitment (standalone link: internal navigation via the right-side sidebar)
	const recruitmentLink = {
		route: { name: "Recruitment", params: { tab: "openings" } },
		label: __("Recruitment"),
		icon: "lucide-user-plus",
	};

	// Lifecycle (standalone link: internal navigation via the right-side sidebar)
	const lifecycleLink = {
		route: { name: "Lifecycle", params: { tab: "onboarding" } },
		label: __("Lifecycle"),
		icon: "lucide-user-check",
	};

	// Leaves (standalone link: internal navigation via the right-side sidebar)
	const leavesLink = {
		route: { name: "Leaves", params: { tab: "applications" } },
		label: __("Leaves"),
		icon: "lucide-calendar",
	};

	// Shift & Attendance (standalone link: internal navigation via the right-side sidebar)
	const attendanceLink = {
		route: { name: "ShiftAttendance", params: { tab: "attendance" } },
		label: __("Shift & Attendance"),
		icon: "lucide-clock",
	};

	// Expenses (standalone link: internal navigation via the right-side sidebar)
	const expensesLink = {
		route: { name: "ExpensesAdmin", params: { tab: "claims" } },
		label: __("Expenses"),
		icon: "lucide-credit-card",
	};

	// Training (standalone link: the area navigates internally through its own
	// right-side sidebar, so the global sidebar only exposes the area entry)
	const trainingLink = {
		route: { name: "Training" },
		label: __("Training"),
		icon: "lucide-graduation-cap",
	};

	// Performance (standalone link: internal navigation via the right-side sidebar)
	const performanceLink = {
		route: { name: "Performance", params: { tab: "appraisals" } },
		label: __("Performance"),
		icon: "lucide-trending-up",
	};

	// Skills (standalone link — no group, no chevron)
	const skillsLink = {
		route: { name: "Skills", params: { tab: "job-profiles" } },
		label: __("Skills"),
		icon: "lucide-target",
	};

	// Analytics (standalone link: internal navigation via the right-side sidebar)
	const analyticsLink = {
		route: { name: "Analytics", params: { tab: "headcount" } },
		label: __("Analytics"),
		icon: "lucide-bar-chart-3",
	};

return [
		// ── Standalone ──────────────────────────────────────────────────
		{ route: { name: "Home" }, label: __("Home"), icon: "lucide-home" },

		// ── Self-service ────────────────────────────────────────────────
		selfServiceGroup,

		// ── Team ────────────────────────────────────────────────────────
		teamSection,

                {
                        route: { name: "Approvals" },
                        label: __("Mes validations"),
                        icon: "lucide-clipboard-check",
                        // Approvers: HR users, Managers (same gating as
                        // /manager/expenses) and users holding the Leave Approver
                        // role — the latter is only auto-assigned via Employee
                        // records, so Manager is what matches document-based
                        // approvers (issue #86).
                        visible: (session) =>
                                session.isHR ||
                                session.isManager ||
                                session.roles.includes("Leave Approver"),
                },

                		// ── HR section (visible to HR users only) ───────────────────────
		{
			section: true,
			label: __("HR"),
			icon: "lucide-briefcase-business",
			storageKey: "hr",
			visible: (session) => session.isHR,
			groups: [
				{
					route: { name: "HR" },
					label: __("HR Dashboard"),
					icon: "lucide-layout-dashboard",
				},
				peopleLink,
				{
					route: { name: "PeopleDocuments" },
					label: __("Documents"),
					icon: "lucide-folder-open",
				},
				recruitmentLink,
				lifecycleLink,
				leavesLink,
				attendanceLink,
				expensesLink,
				trainingLink,
				performanceLink,
				skillsLink,
				analyticsLink,
				{
					route: { name: "HRConfiguration" },
					label: __("Configuration RH"),
					icon: "lucide-settings",
				},
			],
		},
	];
}