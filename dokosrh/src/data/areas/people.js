// People (HR Setup) area configuration. Core business masters are tabs: Employees
// (row-click opens the Directory detail page; New uses a bespoke EmployeeDialog),
// Departments and Designations. Everything else (HR Settings + Group/Grade/Branch/
// Employment Type/ID Document Type) lives behind the Setup gear.
import { createResource } from "frappe-ui";
import EmployeeDialog from "@/components/people/EmployeeDialog.vue";
import PeopleDocuments from "@/pages/PeopleDocuments.vue";
import { recordRoute } from "@/utils/recordRoute";

const peopleSummary = createResource({ url: "hrms.api.dokosrh.get_people_summary" });

export const peopleArea = {
	key: "people",
	label: __("People"),
	icon: "lucide-users",
	routeName: "People",
	basePath: "/people",
	layout: "internal-sidebar",
	header: {
    eyebrow: __("People"),
    icon: "users",
    description: __("Find your employees and manage the essential information about your teams."),
    actions: [
        {
            key: "refresh",
            label: __("refresh"),
            icon: "refresh-cw",
        },
    ],
},
	summary: {
		resource: peopleSummary,
		widgets: [
			{ key: "total_employees", label: __("Active employees") },
			{ key: "departments", label: __("Departments") },
			{ key: "designations", label: __("Designations") },
			{ key: "new_this_year", label: __("New this year") },
		],
	},
	dashboard: {
		title: __("People"),
		widgets: [
			{ type: "compliance", resource: "hrms.api.dokosrh.get_hr_documents_overview" },
				],
	},
	tabs: [
		{
			name: "employees",
			label: __("Employees"),
			icon: "lucide-users",
			config: {
				doctype: "Employee",
				fields: [
					"name",
					"employee_name",
					"designation",
					"department",
					"company",
					"status",
				],
				orderBy: "employee_name asc",
				statusField: "status",
				newLabel: __("New employee"),
				dialog: EmployeeDialog,
				getRowRoute: (row) => recordRoute("Employee", row.name),
				columns: [
					{ key: "employee_name", label: __("Name") },
					{ key: "designation", label: __("Designation") },
					{ key: "department", label: __("Department") },
					{ key: "company", label: __("Company") },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "departments",
			label: __("Departments"),
			icon: "lucide-folder",
			config: {
				doctype: "Department",
				fields: ["name", "department_name", "parent_department", "company"],
				orderBy: "department_name asc",
				newLabel: __("New department"),
				columns: [
					{ key: "department_name", label: __("Name") },
					{ key: "parent_department", label: __("Parent") },
					{ key: "company", label: __("Company") },
				],
			},
		},
		{
			name: "designations",
			label: __("Designations"),
			icon: "lucide-user",
			config: {
				doctype: "Designation",
				fields: ["name", "designation_name"],
				orderBy: "designation_name asc",
				newLabel: __("New designation"),
				columns: [{ key: "designation_name", label: __("Name") }],
			},
		},
		{
		name: "documents",
		label: __("Documents"),
		component: PeopleDocuments,
	},
	],

	setup: {
		title: __("People setup"),
		sections: [
			{
				key: "employee-document-type",
				label: __("Document Types"),
				kind: "config-master",
				doctype: "Employee Document Type",
			},
			{
				key: "hr-settings",
				label: __("HR Settings"),
				kind: "single",
				doctype: "HR Settings",
			},
			{
				key: "employee-group",
				label: __("Employee Groups"),
				kind: "config-master",
				doctype: "Employee Group",
			},
			{
				key: "employee-grade",
				label: __("Employee Grades"),
				kind: "config-master",
				doctype: "Employee Grade",
			},
			{ key: "branch", label: __("Branches"), kind: "config-master", doctype: "Branch" },
			{
				key: "employment-type",
				label: __("Employment Types"),
				kind: "config-master",
				doctype: "Employment Type",
			},
			{
				key: "id-document-type",
				label: __("ID Document Types"),
				kind: "config-master",
				doctype: "Identification Document Type",
			},
		],
	},
};
