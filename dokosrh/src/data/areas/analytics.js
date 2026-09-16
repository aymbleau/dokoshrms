// Analytics area configuration. The backend already ships a large body of HR
// reporting; this area is where /dokosrh finally surfaces it rather than showing
// number-cards alone.
//
// Headcount is a bespoke tab (charts with drill-down); the Reports tab hands off to
// the desk report viewer for the full tabular reports, which already have filters,
// grouping and export and are not worth reimplementing.
import HeadcountTab from "@/components/analytics/HeadcountTab.vue";
import ReportsTab from "@/components/analytics/ReportsTab.vue";

export const analyticsArea = {
	key: "analytics",
	label: __("Analytics"),
	icon: "lucide-bar-chart-3",
	routeName: "Analytics",
	basePath: "/analytics",
	layout: "internal-sidebar",

	tabs: [
		{ name: "headcount", label: __("Headcount"), icon: "lucide-users", component: HeadcountTab },
		{ name: "reports", label: __("Reports"), icon: "lucide-file-bar-chart", component: ReportsTab },
	],
};
