import { createResource } from "frappe-ui";

const managerSummary = createResource({
    url: "hrms.api.dokosrh.get_manager_summary",
    auto: true,
});

export const managerArea = {
    key: "manager",

    header: {
        eyebrow: __("Team Management"),
        icon: "users",
        description: __(
            "Pilotez votre équipe, suivez les absences et gérez les actions à traiter."
        ),
        actions: [
            {
                key: "refresh",
                label: __("Actualiser"),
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