// Shift & Attendance area configuration (HR admin — distinct from self-service
// /attendance). Transactions are tabs; shift/activity/overtime configuration lives
// behind the Setup gear. Summary cards from hrms.api.dokosrh.get_attendance_summary.
import { createResource } from "frappe-ui";
import AttendanceToolDialog from "@/components/attendance/AttendanceToolDialog.vue";

const attendanceSummary = createResource({ url: "hrms.api.dokosrh.get_attendance_summary" });

function attendanceTodayFilter() {
	const today = new Date();
	const localDate = [
		today.getFullYear(),
		String(today.getMonth() + 1).padStart(2, "0"),
		String(today.getDate()).padStart(2, "0"),
	].join("-");
	return [{ fieldname: "attendance_date", operator: "=", value: localDate }];
}

export const attendanceArea = {
	key: "attendance-admin",
	label: __("Shift & Attendance"),
	icon: "lucide-clock",
	routeName: "ShiftAttendance",
	basePath: "/attendance-admin",
	layout: "internal-sidebar",

	summary: {
		mode: "hybrid",
		resource: attendanceSummary,
		common: [
			{ key: "present_today", label: __("Present today") },
			{ key: "absent_today", label: __("Absent today") },
		],
		tabs: {
			requests: [{ key: "pending_requests", label: __("Pending requests") }],
			checkins: [{ key: "checkins_today", label: __("Check-ins today") }],
		},
	},

	// Bulk tools: Mark attendance is a native in-app dialog; the CSV/grid-heavy
	// desk tools are surfaced as hand-offs until they get bespoke ports.
	tools: [
		{ key: "mark-attendance", label: __("Mark attendance"), dialog: AttendanceToolDialog },
		// The Upload Attendance hand-off was removed with the doctype it pointed at
		// (deleted by the v16 delete_upload_attendance_doctype patch, superseded by the
		// Employee Attendance Tool); the link 404s, so it is gone rather than broken.
		{
			key: "shift-assignment-tool",
			label: __("Shift assignment tool (desk)"),
			href: "/app/shift-assignment-tool",
		},
	],

	tabs: [
		{
			name: "attendance",
			label: __("Attendance"),
			icon: "lucide-calendar",
			config: {
				allowFieldSort: true,
				defaultFilters: attendanceTodayFilter,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "shift", label: __("Post / shift") },
					{ fieldname: "attendance_date", label: __("Date") },
					{ fieldname: "status", label: __("Status") },
				],
				sortFields: ["attendance_date", "employee_name", "shift", "status"],
				doctype: "Attendance",
				fields: ["name", "employee_name", "attendance_date", "shift", "status"],
				orderBy: "attendance_date desc",
				statusField: "status",
				newLabel: __("Mark attendance"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "attendance_date", label: __("Date"), type: "date" },
					{ key: "shift", label: __("Shift") },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "requests",
			label: __("Requests"),
			icon: "lucide-file-question",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "shift", label: __("Post / shift") },
					{ fieldname: "from_date", label: __("Date from") },
					{ fieldname: "to_date", label: __("Date to") },
				],
				sortFields: ["from_date", "to_date", "employee_name", "reason"],
				doctype: "Attendance Request",
				fields: ["name", "employee_name", "from_date", "to_date", "reason"],
				orderBy: "creation desc",
				newLabel: __("New request"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "reason", label: __("Reason") },
				],
			},
		},
		{
			name: "checkins",
			label: __("Check-ins"),
			icon: "lucide-clock",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "shift", label: __("Post / shift") },
					{ fieldname: "time", label: __("Date and time") },
					{ fieldname: "log_type", label: __("Type") },
				],
				sortFields: ["time", "employee_name", "shift", "log_type"],
				doctype: "Employee Checkin",
				fields: ["name", "employee_name", "time", "log_type", "shift"],
				orderBy: "time desc",
				newLabel: __("New check-in"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "time", label: __("Time"), type: "datetime" },
					{ key: "log_type", label: __("Type") },
					{ key: "shift", label: __("Shift") },
				],
			},
		},
		{
			name: "shift-assignments",
			label: __("Shift Assignments"),
			icon: "lucide-user-check",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "shift_type", label: __("Post / shift") },
					{ fieldname: "start_date", label: __("Date from") },
					{ fieldname: "status", label: __("Status") },
				],
				sortFields: ["start_date", "end_date", "employee_name", "shift_type", "status"],
				doctype: "Shift Assignment",
				fields: [
					"name",
					"employee_name",
					"shift_type",
					"start_date",
					"end_date",
					"status",
				],
				orderBy: "start_date desc",
				statusField: "status",
				newLabel: __("Assign shift"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "shift_type", label: __("Shift") },
					{ key: "start_date", label: __("From"), type: "date" },
					{ key: "end_date", label: __("To"), type: "date" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "shift-requests",
			label: __("Shift Requests"),
			icon: "lucide-repeat",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "shift_type", label: __("Post / shift") },
					{ fieldname: "from_date", label: __("Date from") },
					{ fieldname: "status", label: __("Status") },
				],
				sortFields: ["from_date", "to_date", "employee_name", "shift_type", "status"],
				doctype: "Shift Request",
				fields: ["name", "employee_name", "shift_type", "from_date", "to_date", "status"],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New shift request"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "shift_type", label: __("Shift") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "timesheets",
			label: __("Timesheets"),
			icon: "lucide-table",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "start_date", label: __("Date from") },
					{ fieldname: "status", label: __("Status") },
				],
				sortFields: ["start_date", "end_date", "employee_name", "total_hours", "status"],
				doctype: "Timesheet",
				fields: [
					"name",
					"employee_name",
					"start_date",
					"end_date",
					"total_hours",
					"status",
				],
				orderBy: "start_date desc",
				statusField: "status",
				newLabel: __("New timesheet"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "start_date", label: __("From"), type: "date" },
					{ key: "end_date", label: __("To"), type: "date" },
					{ key: "total_hours", label: __("Hours"), type: "number" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "overtime",
			label: __("Overtime"),
			icon: "lucide-alert-circle",
			config: {
				allowFieldSort: true,
				quickFilters: [
					{ fieldname: "employee", label: __("Employee") },
					{ fieldname: "posting_date", label: __("Posted date") },
					{ fieldname: "start_date", label: __("Date from") },
				],
				sortFields: ["posting_date", "start_date", "end_date", "employee_name", "total_overtime_duration"],
				doctype: "Overtime Slip",
				fields: [
					"name",
					"employee_name",
					"posting_date",
					"start_date",
					"end_date",
					"total_overtime_duration",
				],
				orderBy: "posting_date desc",
				newLabel: __("New overtime slip"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "posting_date", label: __("Posted"), type: "date" },
					{ key: "start_date", label: __("From"), type: "date" },
					{ key: "end_date", label: __("To"), type: "date" },
					{ key: "total_overtime_duration", label: __("Hours"), type: "number" },
				],
			},
		},
	],

	setup: {
		title: __("Shift & attendance setup"),
		sections: [
			{
				key: "shift-type",
				label: __("Shift Types"),
				kind: "config-master",
				doctype: "Shift Type",
			},
			{
				key: "shift-location",
				label: __("Shift Locations"),
				kind: "config-master",
				doctype: "Shift Location",
			},
			{
				key: "activity-type",
				label: __("Activity Types"),
				kind: "config-master",
				doctype: "Activity Type",
			},
			{
				key: "overtime-type",
				label: __("Overtime Types"),
				kind: "config-master",
				doctype: "Overtime Type",
			},
		],
	},
};
