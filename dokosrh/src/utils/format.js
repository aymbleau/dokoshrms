import dayjs from "@/utils/dayjs";

// Use the account language injected by Frappe, including regional variants.
export function formatDate(value) {
	if (!value) return "";
	const d = dayjs(value);
	if (!d.isValid()) return String(value);
	const language = (window.lang || "en").replaceAll("_", "-");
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
	const language = (window.lang || "en").replaceAll("_", "-");
	return new Intl.DateTimeFormat(language, {
		day: "2-digit",
		month: "short",
		year: "numeric",
		hour: "2-digit",
		minute: "2-digit",
	}).format(d.toDate());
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
