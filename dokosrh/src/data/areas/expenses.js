// Expenses area configuration (HR admin — distinct from self-service /expenses).
// Transactions are tabs; expense/travel/vehicle configuration lives behind the
// Setup gear. Summary cards from hrms.api.dokosrh.get_expenses_summary.
import { createResource } from "frappe-ui";

const expensesSummary = createResource({ url: "hrms.api.dokosrh.get_expenses_summary" });

export const expensesArea = {
	key: "expenses-admin",
	label: __("Expenses"),
	icon: "lucide-credit-card",
	routeName: "ExpensesAdmin",
	basePath: "/expenses-admin",

	summary: {
		resource: expensesSummary,
		widgets: [
			{ key: "pending_claims", label: __("Pending claims") },
			{ key: "approved_this_month", label: __("Approved this month") },
			{ key: "advances_this_month", label: __("Advances this month") },
			{ key: "travel_pending", label: __("Travel requests pending") },
		],
	},

	tabs: [
		{
			name: "claims",
			label: __("Expense Claims"),
			config: {
				doctype: "Expense Claim",
				fields: [
					"name",
					"employee_name",
					"posting_date",
					"total_claimed_amount",
					"currency",
					"approval_status",
				],
				orderBy: "posting_date desc",
				statusField: "approval_status",
				newLabel: __("New claim"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "total_claimed_amount", label: __("Claimed"), type: "currency" },
					{ key: "approval_status", label: __("Status") },
				],
			},
		},
		{
			name: "advances",
			label: __("Advances"),
			config: {
				doctype: "Employee Advance",
				fields: [
					"name",
					"employee_name",
					"posting_date",
					"advance_amount",
					"currency",
					"status",
				],
				orderBy: "posting_date desc",
				statusField: "status",
				newLabel: __("New advance"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "advance_amount", label: __("Amount"), type: "currency" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "travel",
			label: __("Travel Requests"),
			config: {
				doctype: "Travel Request",
				fields: [
					"name",
					"employee_name",
					"travel_type",
					"purpose_of_travel",
					"travel_funding",
				],
				orderBy: "creation desc",
				newLabel: __("New travel request"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "travel_type", label: __("Type") },
					{ key: "purpose_of_travel", label: __("Purpose") },
					{ key: "travel_funding", label: __("Funding") },
				],
			},
		},
		{
			name: "vehicle-logs",
			label: __("Vehicle Logs"),
			config: {
				doctype: "Vehicle Log",
				fields: ["name", "license_plate", "employee", "date", "odometer"],
				orderBy: "date desc",
				newLabel: __("New vehicle log"),
				columns: [
					{ key: "license_plate", label: __("Vehicle") },
					{ key: "employee", label: __("Employee") },
					{ key: "date", label: __("Date"), type: "date" },
					{ key: "odometer", label: __("Odometer"), type: "number" },
				],
			},
		},
	],

	setup: {
		title: __("Expenses setup"),
		sections: [
			{
				key: "expense-claim-type",
				label: __("Expense Claim Types"),
				kind: "config-master",
				doctype: "Expense Claim Type",
			},
			{
				key: "purpose-of-travel",
				label: __("Purposes of Travel"),
				kind: "config-master",
				doctype: "Purpose of Travel",
			},
			{
				key: "vehicle-service-item",
				label: __("Vehicle Service Items"),
				kind: "config-master",
				doctype: "Vehicle Service Item",
			},
		],
	},
};
