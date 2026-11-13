import { createRouter, createWebHistory } from "vue-router";
import { redirectToLogin, session, userResource } from "@/data/session";

const routes = [
	{
		path: "/",
		name: "Home",
		component: () => import("@/components/dashboard/EmployeeDashboard.vue"),
	},

	{
		path: "/manager",
		name: "ManagerDashboard",
		component: () => import("@/components/dashboard/ManagerDashboard.vue"),
		meta: {
			title: "Manager Dashboard",
			requiresManager: true,
		},
	},

	{
		path: "/planning",
		name: "Planning",
		component: () => import("@/pages/Planning.vue"),
		meta: { title: "Planning" },
	},
	{
		path: "/manager/planning",
		redirect: "/planning",
	},

	// ---------------------------------------------------------------------------
	// Employee / self-service
	// ---------------------------------------------------------------------------

	{
		path: "/leave",
		name: "MyLeave",
		component: () => import("@/pages/Leave.vue"),
		meta: { title: "Leave" },
	},

	{
		path: "/profile",
		name: "MyProfile",
		component: () => import("@/pages/MyProfile.vue"),
		meta: { title: "Profile" },
	},

	{
		// V0.9: Hidden from sidebar ("Ma présence") — kept for direct access
		path: "/attendance",
		name: "MyAttendance",
		component: () => import("@/pages/Attendance.vue"),
		meta: { title: "Attendance" },
	},

	{
		// V0.9: Hidden from sidebar ("Mes Dépenses") — kept for direct access
		path: "/expenses",
		name: "MyExpenses",
		component: () => import("@/pages/Expense.vue"),
		meta: { title: "Expenses" },
	},

	{
		// V0.9: Hidden from sidebar ("Mes demandes RH") — kept for direct access
		path: "/requests",
		name: "MyRequests",
		component: () => import("@/pages/Requests.vue"),
		meta: { title: "HR Requests" },
	},

	{
		// Employee training area.
		// IMPORTANT: this must not share /training with the HR area.
		path: "/my-training/:tab?",
		name: "MyTraining",
		component: () => import("@/pages/MyTraining.vue"),
		meta: { title: "My Training" },
	},

	{
		// Employee-facing training programme detail.
		path: "/r/training-program/:name",
		name: "TrainingProgramDetail",
		component: () => import("@/pages/TrainingProgramDetail.vue"),
		meta: { title: "Training Program" },
	},

	{
		path: "/documents",
		name: "MyDocuments",
		component: () => import("@/pages/MyDocuments.vue"),
		meta: { title: "My Documents" },
	},

	{
		path: "/people/documents",
		name: "PeopleDocuments",
		component: () => import("@/pages/PeopleDocuments.vue"),
		meta: {
			requiresHR: true,
		},
	},

	{
		path: "/directory",
		name: "Directory",
		component: () => import("@/pages/Directory.vue"),
		meta: { title: "Directory" },
	},

	{
		// Employee file. Authorisation is enforced server-side by
		// get_employee_file / get_employee_file_tab.
		path: "/directory/:employee/:tab?",
		name: "EmployeeDetail",
		component: () => import("@/pages/EmployeeDetail.vue"),
		meta: { title: "Employee" },
	},

	// ---------------------------------------------------------------------------
	// Dedicated details
	// ---------------------------------------------------------------------------

	{
		path: "/lifecycle/onboarding/:name",
		// Keep direct links from the HR dashboard and existing bookmarks working.
		alias: "/onboarding/:name",
		name: "OnboardingDetail",
		component: () => import("@/pages/OnboardingDetail.vue"),
		meta: {
			title: "Onboarding",
			requiresHR: true,
		},
	},

	{
		// Preserve links already emitted by the HR dashboard while Task details
		// move onto the shared record page.
		path: "/tasks/:name",
		redirect: (to) => ({ name: "Record", params: { slug: "task", name: to.params.name } }),
	},

	{
		// Generic record page.
		// The slug is the doctype slug, not the raw doctype name.
		path: "/r/:slug/:name",
		name: "Record",
		component: () => import("@/pages/RecordPage.vue"),
		meta: { title: "Record" },
	},

	{
		path: "/recruitment/applicants/:name",
		name: "ApplicantDetail",
		component: () => import("@/pages/ApplicantDetail.vue"),
		meta: {
			title: "Applicant",
			requiresHR: true,
		},
	},

	// ---------------------------------------------------------------------------
	// HR areas
	// ---------------------------------------------------------------------------

	{
		path: "/hr/:tab?",
		name: "HR",
		component: () => import("@/pages/HR.vue"),
		meta: {
			title: "HR",
			requiresHR: true,
		},
	},

	{
		path: "/recruitment",
		redirect: "/recruitment/openings",
	},
	{
		path: "/recruitment/:tab",
		name: "Recruitment",
		component: () => import("@/pages/Recruitment.vue"),
		meta: {
			title: "Recruitment",
			requiresHR: true,
		},
	},

	{
		path: "/leaves",
		redirect: "/leaves/applications",
	},
	{
		path: "/leaves/:tab",
		name: "Leaves",
		component: () => import("@/pages/Leaves.vue"),
		meta: {
			title: "Leaves",
			requiresHR: true,
		},
	},

	{
		path: "/attendance-admin",
		redirect: "/attendance-admin/attendance",
	},
	{
		path: "/attendance-admin/requests",
		redirect: "/attendance-admin/shift-requests",
	},
	{
		path: "/attendance-admin/:tab",
		name: "ShiftAttendance",
		component: () => import("@/pages/ShiftAttendance.vue"),
		meta: {
			title: "Shift & Attendance",
			requiresHR: true,
		},
	},

	{
		path: "/people",
		redirect: "/people/employees",
	},
	{
		path: "/people/:tab",
		name: "People",
		component: () => import("@/pages/People.vue"),
		meta: {
			title: "People",
			requiresHR: true,
		},
	},

	{
		path: "/expenses-admin",
		redirect: "/expenses-admin/claims",
	},
	{
		path: "/expenses-admin/:tab",
		name: "ExpensesAdmin",
		component: () => import("@/pages/ExpensesAdmin.vue"),
		meta: {
			title: "Expenses",
			requiresHR: true,
		},
	},

	{
		path: "/lifecycle/onboarding",
		redirect: "/recruitment/onboarding",
	},
	{
		path: "/lifecycle",
		redirect: "/lifecycle/onboarding",
	},
	{
		path: "/lifecycle/:tab",
		name: "Lifecycle",
		component: () => import("@/pages/Lifecycle.vue"),
		meta: {
			title: "Lifecycle",
			requiresHR: true,
		},
	},

	{
		path: "/performance/:tab?",
		name: "Performance",
		component: () => import("@/pages/Performance.vue"),
		meta: {
			title: "Performance",
			requiresHR: true,
		},
	},

	{
		path: "/hr/configuration",
		name: "HRConfiguration",
		component: () => import("@/pages/HRConfiguration.vue"),
		meta: {
			title: "Configuration RH",
			requiresHR: true,
		},
	},

	{
		path: "/skills/:tab?",
		name: "Skills",
		component: () => import("@/pages/Skills.vue"),
		meta: {
			title: "Skills",
			requiresHR: true,
		},
	},

	{
		path: "/skills/job-profiles/:name",
		name: "JobProfileDetail",
		component: () => import("@/pages/JobProfileDetail.vue"),
		meta: {
			title: "Job Profile",
			requiresHR: true,
		},
	},

	// V0.9: Hidden from sidebar ("Talents") — kept for direct access
	// 	{
	// 		path: "/talent/:tab?",
	// 		name: "Talent",
	// 		component: () => import("@/pages/Talent.vue"),
	// 		meta: {
	// 			title: "Career & Succession",
	// 			requiresHR: true,
	// 		},
	// 	},

	{
		path: "/analytics",
		redirect: "/analytics/headcount",
	},
	{
		path: "/analytics/:tab",
		name: "Analytics",
		component: () => import("@/pages/Analytics.vue"),
		meta: {
			title: "Analytics",
			requiresHR: true,
		},
	},

	{
		// HR training area.
		// IMPORTANT: /hr/training is deliberately separate from /my-training.
		path: "/hr/training/:tab?",
		name: "Training",
		component: () => import("@/pages/Training.vue"),
		meta: {
			title: "Training",
			requiresHR: true,
		},
	},

	// ---------------------------------------------------------------------------
	// HR / manager surfaces
	// ---------------------------------------------------------------------------

	{
		// Area-style route (see /leaves, /expenses-admin): the right-sidebar
		// tabs navigate through the `tab` param on the same page.
		path: "/approvals",
		redirect: "/approvals/pending",
	},
	{
		path: "/approvals/:tab",
		name: "Approvals",
		component: () => import("@/pages/Approvals.vue"),
		meta: {
			title: "Approvals",
			requiresApprover: true,
		},
	},

	{
		path: "/roster",
		name: "Roster",
		component: () => import("@/pages/Roster.vue"),
		meta: {
			title: "Roster",
			requiresHR: true,
		},
	},
];

const router = createRouter({
	history: createWebHistory("/dokosrh"),
	routes,
});

// -----------------------------------------------------------------------------
// Authentication guard
// -----------------------------------------------------------------------------

router.beforeEach((to, from, next) => {
	const cookies = new URLSearchParams(document.cookie.split("; ").join("&"));

	const user = cookies.get("user_id");

	if (!user || user === "Guest") {
		redirectToLogin("/dokosrh" + to.fullPath);
		return;
	}

	next();
});

// -----------------------------------------------------------------------------
// Role / session guard
// -----------------------------------------------------------------------------

router.beforeEach(async (to) => {
	// Always await the latest user fetch to avoid stale IndexedDB cache
	// (frappe-ui caches per-origin, not per-user, and never clears on logout).
	try {
		await userResource.promise;
	} catch {
		// Fall through to the session check below.
	}

	if (!session.user || session.user.name === "Guest") {
		redirectToLogin("/dokosrh" + to.fullPath);
		return false;
	}

	if (to.params.slug === "task" && !session.isHR) {
		return { name: "Home" };
	}

	if (to.meta?.requiresApprover) {
		const isLeaveApprover = session.roles.includes("Leave Approver");
		const isExpenseApprover = session.roles.includes("Expense Approver");
		// Managers are approvers for their team; the Leave Approver role
		// alone misses document-based approvers (issue #86), and Expense
		// Approvers see the "Mes validations" entry too.
		return session.isHR || session.isManager || isLeaveApprover || isExpenseApprover
			? true
			: { name: "Home" };
	}

	if (!to.meta?.requiresHR) {
		return true;
	}

	return session.isHR ? true : { name: "Home" };
});

router.beforeEach(async (to) => {
	// Always await the latest user fetch to avoid stale IndexedDB cache
	// (frappe-ui caches per-origin, not per-user, and never clears on logout).
	try {
		await userResource.promise;
	} catch {
		// Fall through to the session check below.
	}

	if (!session.user || session.user.name === "Guest") {
		redirectToLogin("/dokosrh" + to.fullPath);
		return false;
	}

	if (!to.meta?.requiresManager) {
		return true;
	}

	return session.isManager ? true : { name: "Home" };
});

export default router;
