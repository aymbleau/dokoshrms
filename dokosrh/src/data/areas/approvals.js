// Approvals area configuration ("My approvals").
// The sidebar separates pending decisions from read-only history.
// Both views use the same server-scoped dataset.

import ApprovalsList from "@/components/approvals/ApprovalsList.vue";

export const approvalsArea = {
	key: "approvals",
	label: __("My Approvals"),
	icon: "lucide-clipboard-check",
	routeName: "Approvals",
	basePath: "/approvals",
	layout: "internal-sidebar",

tabs: [
    {
        name: "pending",
        label: __("Pending"),
        icon: "lucide-inbox",
        component: ApprovalsList,
        props: { view: "pending" },
    },
    {
        name: "history",
        label: __("History"),
        icon: "lucide-history",
        component: ApprovalsList,
        props: { view: "history" },
    },
],
};
