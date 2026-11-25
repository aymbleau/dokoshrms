import dayjs from "@/utils/dayjs";

// BCP 47 tag of the account language injected by Frappe (e.g. "fr", "en-GB").
export function userLocale() {
	return (window.lang || "en").replaceAll("_", "-");
}

export function getInitials(name, fallback = "") {
	const initials = String(name || "")
		.trim()
		.split(/\s+/)
		.filter(Boolean)
		.slice(0, 2)
		.map((part) => part.charAt(0))
		.join("")
		.toUpperCase();

	return initials || fallback;
}

// Use the account language injected by Frappe, including regional variants.
export function formatDate(value) {
	if (!value) return "";
	const d = dayjs(value);
	if (!d.isValid()) return String(value);
	const language = userLocale();
	return new Intl.DateTimeFormat(language, {
		day: "2-digit",
		month: "short",
		year: "numeric",
	}).format(d.toDate());
}

export function formatDateTime(value) {
	if (!value) return "";
	const d = dayjs(value);
	if (!d.isValid()) return String(value);
	const language = userLocale();
	return new Intl.DateTimeFormat(language, {
		day: "2-digit",
		month: "short",
		year: "numeric",
		hour: "2-digit",
		minute: "2-digit",
	}).format(d.toDate());
}

// `value` is already formatted in the logged-in Frappe user's timezone by the
// server. Format its wall-clock components without converting through the
// browser's potentially different timezone.
export function formatUserDateTime(value) {
	if (!value) return "";
	const [date, time = "00:00:00"] = String(value).replace("T", " ").split(" ");
	const [year, month, day] = date.split("-").map(Number);
	const [hour = 0, minute = 0, second = 0] = time.split(":").map(Number);
	const instant = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
	if (Number.isNaN(instant.getTime())) return String(value);
	const language = userLocale();
	return new Intl.DateTimeFormat(language, {
		day: "2-digit",
		month: "short",
		year: "numeric",
		hour: "2-digit",
		minute: "2-digit",
		timeZone: "UTC",
	}).format(instant);
}

// Compact date range used on request rows.
export function formatDateRange(from, to) {
	if (from && to && from !== to) return `${formatDate(from)} → ${formatDate(to)}`;
	return formatDate(from || to);
}

// Number formatted with the user's locale; amounts get the currency code suffix
// (we avoid hard-coding a symbol — HRMS is multi-company/multi-currency).
export function formatNumber(value, fractions = 2) {
	const n = Number(value || 0);
	return n.toLocaleString(undefined, {
		minimumFractionDigits: fractions,
		maximumFractionDigits: fractions,
	});
}

export function formatAmount(value, currency) {
	const amount = formatNumber(value);
	return currency ? `${amount} ${currency}` : amount;
}
