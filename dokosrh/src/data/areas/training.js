//#dokosrh/src/data/areas/training.js
// Training area configuration. The chain runs left to right across the tabs:
// a need is expressed (Requests), taken into a plan with a budget (Plans),
// scheduled (Events), then assessed (Results, Feedback).
//
// Training Program is the catalogue entry and lives behind the Setup gear; when the
// LMS app is installed a programme also carries the course learners follow.
// Summary from get_training_summary.
import { createResource } from "frappe-ui";
import TrainingPlansBudgetTab from "@/components/training/TrainingPlansBudgetTab.vue";

const trainingSummary = createResource({ url: "hrms.api.dokosrh.get_training_summary" });

export const trainingArea = {
	key: "training",
	icon: "lucide-graduation-cap",
	routeName: "Training",
	basePath: "/training",
	layout: "internal-sidebar",

	header: {
		eyebrow: __("Training"),
		icon: "book-open",
		actions: [
			{
				key: "refresh",
				label: __("Refresh"),
				icon: "refresh-cw",
			},
			{
				key: "new-request",
				label: __("New request"),
				icon: "plus",
				primary: true,
			},
		],
	},

	summary: {
		mode: "hybrid",
		resource: trainingSummary,
		common: [
			{
				key: "open_requests",
				label: __("Open requests"),
				icon: "clipboard",
				description: __("open requests"),
				route: {
					name: "Training",
					params: {
						tab: "requests",
					},
					query: {
						status: "Open",
					},
				},
			},
			{
				key: "upcoming_events",
				label: __("Upcoming events"),
				icon: "calendar",
				description: __("scheduled trainings"),
				route: {
					name: "Training",
					params: {
						tab: "events",
					},
					query: {
						event_status: "Scheduled",
					},
				},
			},
		],
		tabs: {
			requests: [
				{
					key: "approved_requests",
					label: __("Approved requests"),
					icon: "calendar",
					description: __("approved requests"),
					route: {
						name: "Training",
						params: {
							tab: "requests",
						},
						query: {
							status: "Approved",
						},
					},
				},
			],
			events: [
				{
					key: "training_events_this_year",
					label: __("Training events this year"),
					icon: "calendar",
					description: __("trainings planned this year"),
					route: {
						name: "Training",
						params: {
							tab: "events",
						},
						query: {
							year: new Date().getFullYear(),
						},
					},
				},
			],
		},
	},
	tabs: [
		{
			name: "requests",
			label: __("Needs"),
			icon: "lucide-clipboard",
			config: {
				doctype: "Training Request",
				fields: [
					"name",
					"employee_name",
					"department",
					"source",
					"training_program",
					"training_event",
					"priority",
					"estimated_cost",
					"status",
				],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New training need"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "department", label: __("Department") },
					{ key: "source", label: __("Source") },
					{ key: "training_program", label: __("Programme") },
					{ key: "training_event", label: __("Requested Session") },
					{ key: "priority", label: __("Priority") },
					{ key: "estimated_cost", label: __("Estimated"), type: "currency" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "plans",
			label: __("Plan & Budget"),
			icon: "lucide-wallet",
			// Bespoke card view: budget figures read better as envelopes than as
			// table columns. Creation stays on the generic ResourceFormDialog.
			component: TrainingPlansBudgetTab,
		},
		{
			name: "events",
			label: __("Sessions"),
			icon: "lucide-calendar-days",
			config: {
				doctype: "Training Event",
				fields: [
					"name",
					"event_name",
					"training_program",
					"delivery_mode",
					"location",
					"start_time",
					"cost",
					"event_status",
				],
				orderBy: "start_time desc",
				statusField: "event_status",
				newLabel: __("New session"),
				columns: [
					{ key: "event_name", label: __("Session") },
					{ key: "training_program", label: __("Programme") },
					{ key: "delivery_mode", label: __("Mode") },
					{ key: "location", label: __("Location") },
					{ key: "start_time", label: __("Starts"), type: "datetime" },
					{ key: "cost", label: __("Cost"), type: "currency" },
					{ key: "event_status", label: __("Status") },
				],
			},
		},
		{
			name: "results",
			label: __("Results"),
			icon: "lucide-award",
			config: {
				doctype: "Training Result",
				fields: ["name", "training_event", "docstatus"],
				orderBy: "creation desc",
				newLabel: __("New result"),
				// The backend rejects results for non-submitted sessions
				// ("Training Event must be submitted"), so only offer those.
				fieldFilters: { training_event: { docstatus: 1 } },
				fieldHelp: {
					training_event: __("Only submitted training sessions can have results or feedback."),
				},
				columns: [{ key: "training_event", label: __("Session") }],
			},
		},
		{
			name: "feedback",
			label: __("Feedback"),
			icon: "lucide-message-square",
			config: {
				doctype: "Training Feedback",
				fields: ["name", "employee_name", "training_event", "course"],
				orderBy: "creation desc",
				newLabel: __("New feedback"),
				fieldFilters: { training_event: { docstatus: 1 } },
				fieldHelp: {
					training_event: __("Only submitted training sessions can have results or feedback."),
				},
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "training_event", label: __("Session") },
					{ key: "course", label: __("Course") },
				],
			},
		},
	],

	setup: {
		title: __("Training setup"),
		sections: [
			{
				key: "training-program",
				label: __("Training Programmes"),
				kind: "config-master",
				doctype: "Training Program",
			},
		],
	},
};
