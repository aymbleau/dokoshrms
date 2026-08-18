// Skills area configuration. Skill maps (what people declare), job profiles (what
// jobs require) and the gap between the two are tabs; the skill catalogue, its
// categories and the proficiency scale live behind the Setup gear.
//
// The whole area only holds together because both sides of the comparison sit on
// the same 5-point rating scale — Skill Proficiency Level names its steps.
// Summary from get_skills_summary.
import { createResource } from "frappe-ui";
import SkillGapTab from "@/components/skills/SkillGapTab.vue";

const skillsSummary = createResource({ url: "hrms.api.dokosrh.get_skills_summary" });

export const skillsArea = {
	key: "skills",
	label: __("Skills"),
	icon: "lucide-target",
	routeName: "Skills",
	basePath: "/skills",

	header: {
		eyebrow: __("Skills"),
		icon: "target",
		description: __("Manage skills, job profiles and skill gaps."),
		actions: [
			{
				key: "refresh",
				label: __("Refresh"),
				icon: "refresh-cw",
			},
		],
	},

	summary: {
		resource: skillsSummary,
		widgets: [
			{ key: "job_profiles", label: __("Job profiles") },
			{ key: "skills", label: __("Skills in catalogue") },
			{ key: "employees_with_gaps", label: __("Employees with gaps") },
			{ key: "essential_gaps", label: __("Gaps on essential skills") },
		],
	},

	tabs: [
		{
			name: "job-profiles",
			label: __("Job Profiles"),
			config: {
				doctype: "Job Profile",
				fields: [
					"name",
					"job_title",
					"designation",
					"job_family",
					"department",
					"employee_grade",
					"is_key_position",
					"is_active",
				],
				orderBy: "job_title asc",
				newLabel: __("New job profile"),

				getRowRoute: (row) => ({
					name: "JobProfileDetail",
					params: {
						name: row.name,
					},
				}),
				columns: [
					{ key: "job_title", label: __("Job Title") },
					{ key: "designation", label: __("Designation") },
					{ key: "department", label: __("Department") },
					{ key: "job_family", label: __("Job Family") },
				],
			},
		},
		{
			name: "skill-maps",
			label: __("Skill Maps"),
			config: {
				doctype: "Employee Skill Map",
				fields: ["name", "employee", "employee_name", "designation"],
				orderBy: "modified desc",
				newLabel: __("New skill map"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "designation", label: __("Designation") },
				],
			},
		},
		{
			name: "gap",
			label: __("Skill Gap"),
			component: SkillGapTab,
		},
	],

	setup: {
		title: __("Skills setup"),
		sections: [
			{ key: "skill", label: __("Skills"), kind: "config-master", doctype: "Skill" },
			{
				key: "skill-category",
				label: __("Skill Categories"),
				kind: "config-master",
				doctype: "Skill Category",
			},
			{
				key: "skill-proficiency-level",
				label: __("Proficiency Scale"),
				kind: "config-master",
				doctype: "Skill Proficiency Level",
			},
		],
	},
};
