import { createResource } from "frappe-ui";

const hrSummary = createResource({
    url: "hrms.api.dokosrh.get_hr_summary",
});

export const hrArea = {
    key: "hr",
    label: __("HR"),
    icon: "lucide-briefcase-business",
    routeName: "HR",
    basePath: "/hr",

    header: {
        eyebrow: __("Human Resources"),
        icon: "users",
        description: __(
            "Manage your employees and key HR activities."
        ),
        actions: [
            {
                key: "refresh",
                label: __("Refresh"),
                icon: "refresh-cw",
            },
        ],
    },

    summary: {
        resource: hrSummary,
        widgets: [
            {
                key: "active_employees",
                label: __("Active employees"),
                icon: "users",
                route: "/people/employees",
            },
            {
                key: "open_applicants",
                label: __("Open applicants"),
                icon: "user-plus",
                route: "/recruitment",
            },
            {
                key: "active_onboardings",
                label: __("Active onboardings"),
                icon: "user-check",
                route: "/recruitment/onboarding",
            },
            {
                key: "pending_actions",
                label: __("Pending actions"),
                icon: "clipboard",
                route: "/tasks",
            },
            {
                key: "overdue_actions",
                label: __("Overdue actions"),
                icon: "alert-circle",
                route: "/tasks",
            },
        ],
    },
};