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
		routeNames: ["Home"],
		routePrefixes: ["/leave", "/attendance", "/expenses", "/documents", "/my-training", "/my-performance", "/directory"],
		items: [
    {
        route: { name: "Home" },
        label: __("Home"),
        icon: "lucide-home",
    },
    {
        route: { name: "Directory", query: { view: "org" } },
        label: __("Organizational Chart"),
        icon: "lucide-network",
    },
    {
        route: { name: "MyLeave" },
        label: __("My Leave"),
        icon: "lucide-calendar-days",
    },
    {
        route: { name: "MyAttendance" },
        label: __("My attendance"),
        icon: "lucide-clock",
    },
    {
        route: { name: "MyExpenses" },
        label: __("My Expenses"),
        icon: "lucide-receipt",
    },
    {
        route: { name: "MyDocuments" },
        label: __("My Documents"),
        icon: "lucide-folder",
    },
    {
        route: { name: "MyTraining" },
        label: __("My Training"),
        icon: "lucide-graduation-cap",
    },
    {
        route: { name: "MyPerformance" },
        label: __("My evaluations"),
        icon: "lucide-clipboard-check",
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
		route: { name: "Performance" },
		label: __("Performance"),
		icon: "lucide-trending-up",
	};

return [
		// ── Self-service ────────────────────────────────────────────────
		selfServiceGroup,
		{
			route: { name: "Planning" },
			label: __("Planning"),
			icon: "lucide-calendar",
		},
		{
			route: { name: "Approvals", params: { tab: "pending" } },
			label: __("My approvals"),
			icon: "lucide-clipboard-check",
			visible: (session) =>
				session.isHR ||
				session.isManager ||
				session.roles.includes("Leave Approver") ||
				session.roles.includes("Expense Approver"),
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
				leavesLink,
				attendanceLink,
				expensesLink,
				trainingLink,
				performanceLink,
				{
					route: { name: "HRConfiguration" },
					label: __("HR Configuration"),
					icon: "lucide-settings",
				},
			],
		},
	];
}
