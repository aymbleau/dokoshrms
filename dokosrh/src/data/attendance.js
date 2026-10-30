import { createResource } from "frappe-ui";
import dayjs from "@/utils/dayjs";
import { session } from "@/data/session";

const monthStart = () => dayjs().startOf("month").format("YYYY-MM-DD");
const monthEnd = () => dayjs().endOf("month").format("YYYY-MM-DD");

// date -> status map for the current month.
export const attendanceCalendar = createResource({
	url: "hrms.api.get_attendance_calendar_events",
	makeParams: () => ({ from_date: monthStart(), to_date: monthEnd() }),
});

// Active shift assignments for the current employee.
export const myShifts = createResource({ url: "hrms.api.get_shifts" });

export const myShiftRequests = createResource({
	url: "hrms.api.get_shift_requests",
	makeParams: () => ({ employee: session.employee?.name, limit: 20 }),
});

export const myAttendanceRequests = createResource({
	url: "hrms.api.get_attendance_requests",
	makeParams: () => ({ employee: session.employee?.name, limit: 20 }),
});

export const checkinStatus = createResource({
	url: "hrms.api.attendance.get_checkin_status",
	cache: "dokosrh-checkin-status",
	auto: true,
});

export function fetchAttendanceData() {
	if (!session.employee?.name) return;
	attendanceCalendar.fetch();
	myShifts.fetch();
	myShiftRequests.fetch();
	myAttendanceRequests.fetch();
	checkinStatus.fetch();
}

// Mutations
export const checkin = createResource({ url: "hrms.api.attendance.employee_checkin" });
export const createAttendanceRequest = createResource({
	url: "hrms.api.attendance.create_attendance_request",
});
export { withdrawRequest } from "@/data/requests";
