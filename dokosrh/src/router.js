import { createRouter, createWebHistory } from "vue-router";
import { redirectToLogin, session, userResource } from "@/data/session";

const routes = [
	{
		path: "/",
		name: "Home",
		component: () => import("@/pages/Home.vue"),
	},
	{
		path: "/manager",
		name: "ManagerDashboard",
		component: () => import("@/components/dashboard/ManagerDashboard.vue"),
		meta: {
			title: "Manager Dashboard",
			//requiresManager: true,
		},
	},
	{
		path: "/hr",
		name: "HRDashboard",
		component: () => import("@/pages/HR.vue"),
		meta: {
			title: "HR Dashboard",
			requiresHR: true,
		},
	},
	{
		path: "/leave",
		name: "MyLeave",
		component: () => import("@/pages/Leave.vue"),
		meta: { title: "Leave" },
	},
	{
		path: "/attendance",
		name: "MyAttendance",
		component: () => import("@/pages/Attendance.vue"),
		meta: { title: "Attendance" },
	},
	{
		path: "/expenses",
		name: "MyExpenses",
		component: () => import("@/pages/Expense.vue"),
		meta: { title: "Expenses" },
	},
	{
		path: "/requests",
		name: "MyRequests",
		component: () => import("@/pages/Requests.vue"),
		meta: { title: "HR Requests" },
	},
{
    path: "/training/:tab?",
    name: "MyTraining",
    component: () => import("@/pages/MyTraining.vue"),
    meta: { title: "My Training" },
},
	//{
	//path: "/grievances",
	//name: "MyGrievances",
	//component: () => import("@/pages/Grievances.vue"),
	//meta: { title: "My Grievances" },
	//},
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
	},
	{
		path: "/directory",
		name: "Directory",
		component: () => import("@/pages/Directory.vue"),
		meta: { title: "Directory" },
	},
	{
		// The Employee file. Authorisation is enforced server-side by
		// get_employee_file / get_employee_file_tab, so no requiresHR meta here.
		// The optional :tab makes each section of the file deep-linkable; the old
		// /directory/:employee URL still works and lands on the first tab.
		path: "/directory/:employee/:tab?",
		name: "EmployeeDetail",
		component: () => import("@/pages/EmployeeDetail.vue"),
		meta: { title: "Employee" },
	},
	{
		path: "/lifecycle/onboarding/:name",
		name: "OnboardingDetail",
		component: () => import("@/pages/OnboardingDetail.vue"),
		meta: { title: "Onboarding", requiresHR: true },
	},
	{
		// Generic record page. No requiresHR: an employee opens their own leave
		// request here too — get_record enforces the allow-list and permissions.
		// The slug (not the raw doctype) keeps the URL shareable.
		path: "/r/:slug/:name",
		name: "Record",
		component: () => import("@/pages/RecordPage.vue"),
		meta: { title: "Record" },
	},
	{
		path: "/onboarding/:name",
		name: "OnboardingDetails",
		component: () => import("@/pages/OnboardingDetail.vue"),
		meta: { title: "Onboarding", requiresHR: true },
	},
	{
		path: "/recruitment/applicants/:name",
		name: "ApplicantDetail",
		component: () => import("@/pages/ApplicantDetail.vue"),
		meta: { title: "Applicant", requiresHR: true },
	},
	// HR area pages (one per ported workspace). The optional :tab param selects the
	// active tab so each list is deep-linkable; AreaPage falls back to the first tab.
	// HR area pages
	{
		path: "/hr/:tab?",
		name: "HR",
		component: () => import("@/pages/HR.vue"),
		meta: { title: "HR", requiresHR: true },
	},
	{
		path: "/recruitment/:tab?",
		name: "Recruitment",
		component: () => import("@/pages/Recruitment.vue"),
		meta: { title: "Recruitment", requiresHR: true },
	},
	{
		path: "/leaves/:tab?",
		name: "Leaves",
		component: () => import("@/pages/Leaves.vue"),
		meta: { title: "Leaves", requiresHR: true },
	},
	{
		path: "/attendance-admin/:tab?",
		name: "ShiftAttendance",
		component: () => import("@/pages/ShiftAttendance.vue"),
		meta: { title: "Shift & Attendance", requiresHR: true },
	},
	{
		path: "/people/:tab?",
		name: "People",
		component: () => import("@/pages/People.vue"),
		meta: { title: "People", requiresHR: true },
	},
	{
		path: "/expenses-admin/:tab?",
		name: "ExpensesAdmin",
		component: () => import("@/pages/ExpensesAdmin.vue"),
		meta: { title: "Expenses", requiresHR: true },
	},
	{
		path: "/lifecycle/:tab?",
		name: "Lifecycle",
		component: () => import("@/pages/Lifecycle.vue"),
		meta: { title: "Lifecycle", requiresHR: true },
	},
	{
		path: "/performance/:tab?",
		name: "Performance",
		component: () => import("@/pages/Performance.vue"),
		meta: { title: "Performance", requiresHR: true },
	},
	{
		path: "/skills/:tab?",
		name: "Skills",
		component: () => import("@/pages/Skills.vue"),
		meta: { title: "Skills", requiresHR: true },
	},
	{
		path: "/talent/:tab?",
		name: "Talent",
		component: () => import("@/pages/Talent.vue"),
		meta: { title: "Career & Succession", requiresHR: true },
	},
	{
		path: "/analytics/:tab?",
		name: "Analytics",
		component: () => import("@/pages/Analytics.vue"),
		meta: { title: "Analytics", requiresHR: true },
	},
	{
		path: "/training/:tab?",
		name: "Training",
		component: () => import("@/pages/Training.vue"),
		meta: { title: "Training", requiresHR: true },
	},
	// HR / manager surfaces
	{
		path: "/approvals",
		name: "Approvals",
		component: () => import("@/pages/Approvals.vue"),
		meta: { title: "Approvals", requiresHR: true },
	},
	{
		path: "/roster",
		name: "Roster",
		component: () => import("@/pages/Roster.vue"),
		meta: { title: "Roster", requiresHR: true },
	},
];

const router = createRouter({
	history: createWebHistory("/dokosrh"),
	routes,
});

// Auth guard: bounce guests to the Frappe login, preserving the target path.
router.beforeEach((to, from, next) => {
	const cookies = new URLSearchParams(document.cookie.split("; ").join("&"));
	const user = cookies.get("user_id");
	if (!user || user === "Guest") {
		redirectToLogin("/dokosrh" + to.fullPath);
		return;
	}
	next();
});

// Role and session guard: protect all routes from expired/Guest sessions, and restrict HR routes.
router.beforeEach(async (to) => {
	// Ensure current user info is fetched before resolving any route.
	if (!userResource.fetched) {
		try {
			await userResource.promise;
		} catch {
			// fall through to the Guest check below
		}
	}
	// `session.user` unwraps userResource's `{ message: … }` envelope. Reading `.name`
	// straight off `.data` always yielded undefined, so this guard never fired; a
	// rejected fetch (dead session) also leaves `.data` null, hence the `!user` case.
	if (!session.user || session.user.name === "Guest") {
		redirectToLogin("/dokosrh" + to.fullPath);
		return false;
	}
	if (!to.meta?.requiresHR) return true;
	return session.isHR ? true : { name: "Home" };
});

export default router;
