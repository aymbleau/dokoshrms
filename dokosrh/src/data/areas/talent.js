// Talent area configuration: career and succession. Succession plans, talent
// reviews (the nine-box) and candidate pools are tabs.
//
// There is no Setup gear here — the masters this area depends on (Job Profile,
// Appraisal Cycle) are configured from the Skills and Performance areas, and
// duplicating them would give two places to edit the same thing.
// Summary from get_talent_summary.
import { createResource } from "frappe-ui";
import NineBoxTab from "@/components/talent/NineBoxTab.vue";

const talentSummary = createResource({ url: "hrms.api.dokosrh.get_talent_summary" });

export const talentArea = {
	key: "talent",
	label: __("Career & Succession"),
	icon: "lucide-trending-up",
	routeName: "Talent",
	basePath: "/talent",

	summary: {
		resource: talentSummary,
		widgets: [
			{ key: "key_positions", label: __("Key positions") },
			{ key: "succession_plans", label: __("Active succession plans") },
			{ key: "exposed_key_positions", label: __("Without a ready successor") },
			{ key: "high_potentials", label: __("High potentials") },
		],
	},

	tabs: [
		{
			name: "succession",
			label: __("Succession Plans"),
			config: {
				doctype: "Succession Plan",
				fields: [
					"name",
					"job_profile",
					"incumbent_name",
					"department",
					"risk_of_loss",
					"status",
				],
				orderBy: "modified desc",
				statusField: "status",
				newLabel: __("New succession plan"),
				columns: [
					{ key: "job_profile", label: __("Key Position") },
					{ key: "incumbent_name", label: __("Incumbent") },
					{ key: "department", label: __("Department") },
					{ key: "risk_of_loss", label: __("Risk of Loss") },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "reviews",
			label: __("Talent Reviews"),
			config: {
				doctype: "Talent Review",
				fields: [
					"name",
					"employee_name",
					"department",
					"review_cycle",
					"nine_box_cell",
					"is_high_potential",
				],
				orderBy: "review_date desc",
				newLabel: __("New talent review"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "department", label: __("Department") },
					{ key: "review_cycle", label: __("Cycle") },
					{ key: "nine_box_cell", label: __("Position") },
					{ key: "is_high_potential", label: __("High Potential") },
				],
			},
		},
		{
			name: "nine-box",
			label: __("Nine-Box Grid"),
			component: NineBoxTab,
		},
		{
			name: "pools",
			label: __("Talent Pools"),
			config: {
				doctype: "Talent Pool",
				fields: ["name", "pool_name", "job_family", "designation", "is_active"],
				orderBy: "modified desc",
				newLabel: __("New talent pool"),
				columns: [
					{ key: "pool_name", label: __("Pool") },
					{ key: "job_family", label: __("Family") },
					{ key: "designation", label: __("Designation") },
					{ key: "is_active", label: __("Active") },
				],
			},
		},
	],
};
