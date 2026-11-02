import { createResource } from "frappe-ui";

const managerSummary = createResource({
    url: "hrms.api.dashboard.get_manager_summary",
    auto: true,
});

export const managerArea = {
    key: "manager",

    header: {
        eyebrow: __("Team Management"),
        icon: "users",
        description: __(
            "Manage your team, track time off and handle pending actions."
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
        resource: managerSummary,

        widgets: [
            {
                key: "team_members",
                label: __("My team"),
            },
            {
                key: "present_today",
                label: __("Present today"),
            },
            {
                key: "on_leave_today",
                label: __("On leave today"),
            },
            {
                key: "pending_approvals",
                label: __("Pending approvals"),
            },
        ],
    },
};