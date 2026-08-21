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

export function getSidebarSections() {
	// Self-service
	const selfServiceGroup = {
		label: __("My Space"),
		icon: "lucide-user",
		storageKey: "my-space",
		routePrefixes: ["/leave", "/attendance", "/expenses", "/documents", "/requests", "/my-training"],
		items: [
			{ route: { name: "MyLeave" }, label: __("My Leave") },
			{ route: { name: "MyAttendance" }, label: __("My Time") },
			{ route: { name: "MyExpenses" }, label: __("My Expenses") },
			{ route: { name: "MyDocuments" }, label: __("My Documents") },
			{ route: { name: "MyRequests" }, label: __("My HR Requests") },
			{ route: { name: "MyTraining" }, label: __("My Training") },
		],
	};

	// Team
	const teamGroup = {
		label: __("Team"),
		icon: "lucide-users",
		storageKey: "team",
		routePrefixes: ["/manager", "/roster", "/directory"],
		items: [
			{ route: { name: "ManagerDashboard" }, label: __("Manager Dashboard"), icon: "lucide-layout-dashboard" },
			{ route: { name: "Roster" }, label: __("My Team") },
			{ route: { name: "Directory" }, label: __("Directory") },
		],
	};

	// People
	const peopleGroup = {
		label: __("People"),
		icon: "lucide-users-round",
		storageKey: "people",
		routePrefix: "/people",
		items: [
			{ route: { name: "People", params: { tab: "employees" } }, label: __("Employees") },
			{ route: { name: "People", params: { tab: "departments" } }, label: __("Departments") },
			{ route: { name: "People", params: { tab: "designations" } }, label: __("Functions") },
		],
	};

	// Recruitment
	const recruitmentGroup = {
		label: __("Recruitment"),
		icon: "lucide-user-plus",
		storageKey: "recruitment",
		routePrefix: "/recruitment",
		items: [
			{ route: { name: "Recruitment" }, label: __("Recruitment") },
			{ route: { name: "Recruitment", params: { tab: "openings" } }, label: __("Job Openings") },
			{ route: { name: "Recruitment", params: { tab: "applicants" } }, label: __("Applications") },
			{ route: { name: "Recruitment", params: { tab: "interviews" } }, label: __("Interviews") },
			{ route: { name: "Recruitment", params: { tab: "offers" } }, label: __("Job Offers") },
		],
	};

	// Lifecycle
	const lifecycleGroup = {
		label: __("Employee Lifecycle"),
		icon: "lucide-refresh-cw",
		storageKey: "lifecycle",
		routePrefix: "/lifecycle",
		items: [
			{ route: { name: "Lifecycle" }, label: __("Lifecycle Dashboard") },
			{ route: { name: "Lifecycle", params: { tab: "onboarding" } }, label: __("Onboarding") },
			{ route: { name: "Lifecycle", params: { tab: "separations" } }, label: __("Separations") },
			{ route: { name: "Lifecycle", params: { tab: "grievances" } }, label: __("Grievances") },
		],
	};

	// Time & Absence
	const timeAbsenceGroup = {
		label: __("Time & Absence"),
		icon: "lucide-clock",
		storageKey: "time-absence",
		routePrefixes: ["/leaves", "/attendance-admin"],
		items: [
			{ route: { name: "Leaves", params: { tab: "allocations" } }, label: __("Allocations") },
			{ route: { name: "ShiftAttendance", params: { tab: "attendance" } }, label: __("Attendance") },
			{ route: { name: "ShiftAttendance", params: { tab: "shift-assignments" } }, label: __("Shifts") },
			{ route: { name: "ShiftAttendance", params: { tab: "timesheets" } }, label: __("Hours") },
			{ route: { name: "ShiftAttendance", params: { tab: "overtime" } }, label: __("Overtime") },
		],
	};

	// Expenses
	const expensesGroup = {
		label: __("Expenses"),
		icon: "lucide-credit-card",
		storageKey: "expenses",
		routePrefix: "/expenses-admin",
		items: [
			{ route: { name: "ExpensesAdmin", params: { tab: "claims" } }, label: __("Expense Claims") },
			{ route: { name: "ExpensesAdmin", params: { tab: "advances" } }, label: __("Advances") },
			{ route: { name: "ExpensesAdmin", params: { tab: "travel" } }, label: __("Travel") },
			{ route: { name: "ExpensesAdmin", params: { tab: "vehicle-logs" } }, label: __("Vehicles") },
		],
	};

	// Training
	const trainingGroup = {
		label: __("Training"),
		icon: "lucide-graduation-cap",
		storageKey: "training",
		routePrefix: "/hr/training",
		items: [
			{ route: { name: "Training" }, label: __("Training") },
			{ route: { name: "Training", params: { tab: "requests" } }, label: __("Training Needs") },
			{ route: { name: "Training", params: { tab: "plans" } }, label: __("Training Plans") },
			{ route: { name: "Training", params: { tab: "events" } }, label: __("Training Sessions") },
		],
	};

	// Performance
	const performanceGroup = {
		label: __("Performance"),
		icon: "lucide-trending-up",
		storageKey: "performance",
		routePrefix: "/performance",
		items: [
			{ route: { name: "Performance", params: { tab: "appraisals" } }, label: __("Appraisals") },
			{ route: { name: "Performance", params: { tab: "goals" } }, label: __("Goals") },
			{ route: { name: "Performance", params: { tab: "feedback" } }, label: __("Feedback") },
		],
	};

	// Skills (standalone link — no group, no chevron)
	const skillsLink = {
		route: { name: "Skills", params: { tab: "job-profiles" } },
		label: __("Skills"),
		icon: "lucide-target",
	};

	// Talent
	const talentGroup = {
		label: __("Talent"),
		icon: "lucide-star",
		storageKey: "talent",
		routePrefix: "/talent",
		items: [
			{ route: { name: "Talent", params: { tab: "succession" } }, label: __("Succession") },
			{ route: { name: "Talent", params: { tab: "pools" } }, label: __("Talent Pools") },
		],
	};

	// Analytics
	const analyticsGroup = {
		label: __("Analytics"),
		icon: "lucide-bar-chart-3",
		storageKey: "analytics",
		routePrefix: "/analytics",
		items: [
			{ route: { name: "Analytics", params: { tab: "headcount" } }, label: __("Headcount") },
			{ route: { name: "Analytics", params: { tab: "reports" } }, label: __("Reports") },
		],
	};

	return [
		// ── Standalone ──────────────────────────────────────────────────
		{ route: { name: "Home" }, label: __("Home"), icon: "lucide-home" },

		// ── Self-service ────────────────────────────────────────────────
		selfServiceGroup,

		// ── Team ────────────────────────────────────────────────────────
		teamGroup,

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
				peopleGroup,
				{
					route: { name: "PeopleDocuments" },
					label: __("Documents"),
					icon: "lucide-folder-open",
				},
				recruitmentGroup,
				lifecycleGroup,
				timeAbsenceGroup,
				trainingGroup,
				performanceGroup,
				skillsLink,
				talentGroup,
				expensesGroup,
				analyticsGroup,
			],
		},
	];
}
