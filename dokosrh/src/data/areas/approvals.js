// Approvals area configuration ("My approvals").
// The sidebar separates pending decisions from read-only history.
// Both views use the same server-scoped dataset.

import ApprovalsList from "@/components/approvals/ApprovalsList.vue";

export const approvalsArea = {
	key: "approvals",
	get label() {
		return __("My Approvals");
	},
	icon: "lucide-clipboard-check",
	routeName: "Approvals",
	basePath: "/approvals",
	backTo: { name: "Home" },
	layout: "internal-sidebar",

	tabs: [
		{
			name: "pending",
			get label() {
				return __("Pending");
			},
			icon: "lucide-inbox",
			component: ApprovalsList,
			props: { view: "pending" },
		},
		{
			name: "history",
			get label() {
				return __("History");
			},
			icon: "lucide-history",
			component: ApprovalsList,
			props: { view: "history" },
		},
	],
};
