import { createRouter, createWebHistory } from "@ionic/vue-router"

import TabbedView from "@/views/TabbedView.vue"
import attendanceRoutes from "./attendance"
import leaveRoutes from "./leaves"
import claimRoutes from "./claims"
import expenseRoutes from "./expense"
import employeeAdvanceRoutes from "./advances"
import salarySlipRoutes from "./salary_slips"
import TimesheetRoutes from "./timesheet"

const routes = [
    {
        path: "/",
        redirect: "/home",
    },
    {
        path: "/",
        component: TabbedView,
        children: [
            {
                path: "",
                redirect: "/home",
            },
            {
                path: "/home",
                name: "Home",
                component: () => import("@/views/Home.vue"),
            },
            {
                path: "/scan",
                name: "ScanDashboard",
                component: () => import("@/views/scan/Dashboard.vue"),
            },
            {
                path: "/dashboard/attendance",
                name: "AttendanceDashboard",
                component: () => import("@/views/attendance/Dashboard.vue"),
            },
            {
                path: "/dashboard/leaves",
                name: "LeavesDashboard",
                component: () => import("@/views/leave/Dashboard.vue"),
            },
            {
                path: "/dashboard/expense-claims",
                name: "ExpenseClaimsDashboard",
                component: () => import("@/views/expense_claim/Dashboard.vue"),
            },
            {
                path: "/dashboard/expense",
                name: "ExpenseDashboard",
                component: () => import("@/views/expense/Dashboard.vue"),
            },
            {
                path: "/dashboard/salary-slips",
                name: "SalarySlipsDashboard",
                component: () => import("@/views/salary_slip/Dashboard.vue"),
            },
			{
    			path: "/onboarding",
    			name: "OnboardingDashboard",
    			component: () => import("@/views/onboarding/OnboardingDashboard.vue"),
	},
	{
    path: "/onboarding/:name",
    name: "OnboardingDetails",
    component: () =>
        import("@/views/onboarding/OnboardingDetails.vue"),
	},
            
        ],
    },
    {
        path: "/login",
        name: "Login",
        component: () => import("@/views/Login.vue"),
    },
    {
        path: "/forgot-password",
        name: "ForgotPassword",
        component: () => import("@/views/ForgotPassword.vue"),
    },
    {
        path: "/profile",
        name: "Profile",
        component: () => import("@/views/Profile.vue"),
    },
    {
        path: "/notifications",
        name: "Notifications",
        component: () => import("@/views/Notifications.vue"),
    },
    {
        path: "/settings",
        name: "Settings",
        component: () => import("@/views/AppSettings.vue"),
    },
    {
        path: "/change-password",
        name: "ChangePassword",
        component: () => import("@/views/ChangePassword.vue"),
    },
    {
        path: "/invalid-employee",
        name: "InvalidEmployee",
        component: () => import("@/views/InvalidEmployee.vue"),
    },
    ...attendanceRoutes,
    ...leaveRoutes,
    ...TimesheetRoutes,
    ...claimRoutes,
    ...expenseRoutes,
    ...employeeAdvanceRoutes,
    ...salarySlipRoutes,
]

const router = createRouter({
    history: createWebHistory("/hrms"),
    routes,
})

export default router