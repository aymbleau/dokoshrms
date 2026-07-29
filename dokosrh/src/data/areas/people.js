// People (HR Setup) area configuration. Core business masters are tabs: Employees
// (row-click opens the Directory detail page; New uses a bespoke EmployeeDialog),
// Departments and Designations. Everything else (HR Settings + Group/Grade/Branch/
// Employment Type/ID Document Type) lives behind the Setup gear.
import { createResource } from "frappe-ui";
import EmployeeDialog from "@/components/people/EmployeeDialog.vue";

const peopleSummary = createResource({ url: "hrms.api.dokosrh.get_people_summary" });

export const peopleArea = {
	key: "people",
	label: __("People"),
	icon: "lucide-users",
	routeName: "People",
	basePath: "/people",

	summary: {
		resource: peopleSummary,
		widgets: [
			{ key: "total_employees", label: __("Active employees") },
			{ key: "departments", label: __("Departments") },
			{ key: "designations", label: __("Designations") },
			{ key: "new_this_year", label: __("New this year") },
		],
	},

	tabs: [
		{
			name: "employees",
			label: __("Employees"),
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
				getRowRoute: (row) => ({ name: "EmployeeDetail", params: { employee: row.name } }),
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
			config: {
				doctype: "Designation",
				fields: ["name", "designation_name"],
				orderBy: "designation_name asc",
				newLabel: __("New designation"),
				columns: [{ key: "designation_name", label: __("Name") }],
			},
		},
		{
			// The vault, HR-side: both the documents employees supply and the ones the
			// company produces. Row-level permissions do the scoping server-side, so
			// this list shows exactly what the caller is allowed to see.
			name: "documents",
			label: __("Documents"),
			config: {
				doctype: "Employee Document",
				fields: [
					"name",
					"employee_name",
					"document_type",
					"side",
					"is_confidential",
					"valid_until",
				],
				orderBy: "creation desc",
				newLabel: __("File a document"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "document_type", label: __("Document") },
					{ key: "side", label: __("Side") },
					{ key: "is_confidential", label: __("Confidential") },
					{ key: "valid_until", label: __("Valid Until"), type: "date" },
				],
			},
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
