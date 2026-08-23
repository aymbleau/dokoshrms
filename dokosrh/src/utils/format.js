import dayjs from "@/utils/dayjs";

// Short, locale-ish date — e.g. "12 Jun 2026". Falls back to the raw value.
export function formatDate(value) {
	if (!value) return "";
	const d = dayjs(value);
	return d.isValid() ? d.format("DD MMM YYYY") : String(value);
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
