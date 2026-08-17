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
            "Pilotez vos collaborateurs et les principales actions RH."
        ),
        actions: [
            {
                key: "refresh",
                label: __("refresh"),
                icon: "refresh-cw",
            },
        ],
    },

    summary: {
        resource: hrSummary,
        widgets: [
            {
                key: "active_employees",
                label: __("active employees"),
                icon: "users",
                route: "/people/employees",
            },
            {
                key: "open_applicants",
                label: __("open applicants"),
                icon: "user-plus",
                route: "/recruitment",
            },
            {
                key: "active_onboardings",
                label: __("actives onboardings"),
                icon: "user-check",
                route: "/lifecycle/onboarding",
            },
            {
                key: "pending_actions",
                label: __("pending actions"),
                icon: "clipboard",
                route: "/tasks",
            },
            {
                key: "overdue_actions",
                label: __("overdue actions"),
                icon: "alert-circle",
                route: "/tasks",
            },
        ],
    },
};