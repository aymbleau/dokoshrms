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

export const myCheckins = createResource({ url: "hrms.api.dokosrh.get_my_employee_checkins" });
export const myCheckinCorrectionRequests = createResource({
	url: "hrms.api.dokosrh.get_my_checkin_correction_requests",
});

export const checkinStatus = createResource({
	url: "hrms.api.dokosrh.get_checkin_status",
	cache: "dokosrh-checkin-status",
	auto: true,
});

export function fetchAttendanceData() {
	if (!session.employee?.name) return;
	attendanceCalendar.fetch();
	myShifts.fetch();
	myShiftRequests.fetch();
	myAttendanceRequests.fetch();
	myCheckins.fetch();
	myCheckinCorrectionRequests.fetch();
	checkinStatus.fetch();
}

// Mutations
export const checkin = createResource({ url: "hrms.api.dokosrh.employee_checkin" });

export async function submitCheckin(log_type) {
	const params = { log_type };
	if (checkinStatus.data?.geolocation_required) {
		const position = await getCurrentPosition();
		params.latitude = position.coords.latitude;
		params.longitude = position.coords.longitude;
	}
	return checkin.submit(params);
}

function getCurrentPosition() {
	if (!navigator.geolocation) {
		return Promise.reject(
			geolocationError(
				__("Geolocation is unavailable. Open DokosRH over HTTPS or use a supported browser."),
			),
		);
	}
	return new Promise((resolve, reject) => {
		navigator.geolocation.getCurrentPosition(resolve, reject, {
			enableHighAccuracy: true,
			timeout: 10000,
			maximumAge: 0,
		});
	}).catch((error) => {
		const message =
			error.code === 1
				? __("Location access was denied. Allow location access in your browser settings, then try again.")
				: __("Your location is unavailable. Check your device location settings and try again.");
		throw geolocationError(message);
	});
}

function geolocationError(message) {
	const error = new Error(message);
	error.name = "GeolocationError";
	return error;
}

export { withdrawRequest } from "@/data/requests";
