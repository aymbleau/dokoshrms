// The filter model behind the area list tabs.
//
// A filter row is `{ fieldname, operator, value }` — the shape ListFilter edits.
// This module owns everything that is not presentation: which operators a
// fieldtype accepts, how they read in the UI, and how a set of rows becomes
// Frappe's list-filter syntax.
//
// Filters and search are evaluated SERVER-side (they go into
// frappe.client.get_list), not over the rows already loaded: a tab shows at most
// `pageLength` rows, so filtering client-side would only ever search the first
// page and quietly claim it was the whole list.

const TEXT_OPERATORS = ["like", "not like", "=", "!=", "in", "not in", "is set", "is not set"];
const CHOICE_OPERATORS = ["=", "!=", "in", "not in", "is set", "is not set"];
const NUMBER_OPERATORS = ["=", "!=", ">", "<", ">=", "<="];
const DATE_OPERATORS = ["between", "timespan", "=", ">", "<", ">=", "<=", "is set", "is not set"];
const CHECK_OPERATORS = ["="];

const NUMBER_FIELDTYPES = new Set(["Int", "Float", "Currency", "Percent", "Rating", "Duration"]);
const DATE_FIELDTYPES = new Set(["Date", "Datetime"]);
const CHOICE_FIELDTYPES = new Set(["Select", "Link", "Dynamic Link"]);
const TEXT_FIELDTYPES = new Set([
	"Data",
	"Small Text",
	"Text",
	"Long Text",
	"Code",
	"Text Editor",
	"Markdown Editor",
	"HTML Editor",
	"Read Only",
	"Phone",
]);

/** Operators offered for a fieldtype, the most useful one first (it becomes the default). */
export function operatorsFor(fieldtype) {
	if (fieldtype === "Check") return CHECK_OPERATORS;
	if (NUMBER_FIELDTYPES.has(fieldtype)) return NUMBER_OPERATORS;
	if (DATE_FIELDTYPES.has(fieldtype)) return DATE_OPERATORS;
	if (fieldtype === "Time") return NUMBER_OPERATORS;
	// Link and Select match a whole value, so "contains" would only mislead.
	if (CHOICE_FIELDTYPES.has(fieldtype)) return CHOICE_OPERATORS;
	return TEXT_OPERATORS;
}

/** How an operator reads for this fieldtype ("is after" for a date, "is greater than" otherwise). */
export function operatorLabel(operator, fieldtype) {
	const chronological = DATE_FIELDTYPES.has(fieldtype);
	switch (operator) {
		case "like":
			return __("contains");
		case "not like":
			return __("does not contain");
		case "=":
			return __("is");
		case "!=":
			return __("is not");
		case "in":
			return __("is one of");
		case "not in":
			return __("is none of");
		case ">":
			return chronological ? __("is after") : __("is greater than");
		case "<":
			return chronological ? __("is before") : __("is less than");
		case ">=":
			return chronological ? __("is on or after") : __("is at least");
		case "<=":
			return chronological ? __("is on or before") : __("is at most");
		case "between":
			return __("is between");
		case "timespan":
			return __("is within");
		case "is set":
			return __("is set");
		case "is not set":
			return __("is empty");
		default:
			return operator;
	}
}

/** Relative periods for the "is within" operator — resolved server-side by Frappe. */
export function timespanOptions() {
	return [
		{ label: __("Today"), value: "today" },
		{ label: __("Yesterday"), value: "yesterday" },
		{ label: __("Tomorrow"), value: "tomorrow" },
		{ label: __("This Week"), value: "this week" },
		{ label: __("This Month"), value: "this month" },
		{ label: __("This Quarter"), value: "this quarter" },
		{ label: __("This Year"), value: "this year" },
		{ label: __("Last Week"), value: "last week" },
		{ label: __("Last Month"), value: "last month" },
		{ label: __("Last Quarter"), value: "last quarter" },
		{ label: __("Last 6 Months"), value: "last 6 months" },
		{ label: __("Last Year"), value: "last year" },
		{ label: __("Next Week"), value: "next week" },
		{ label: __("Next Month"), value: "next month" },
		{ label: __("Next Quarter"), value: "next quarter" },
		{ label: __("Next 6 Months"), value: "next 6 months" },
		{ label: __("Next Year"), value: "next year" },
	];
}

/** Which control the value takes — the one thing both the editor and the summary need to agree on. */
export function valueKind(operator, fieldtype) {
	if (operator === "is set" || operator === "is not set") return "none";
	if (operator === "between") return "range";
	if (operator === "timespan") return "timespan";
	// A "contains" or "is one of" match is free text even on a Link or a Select:
	// the first is a substring, the second a list.
	if (["like", "not like", "in", "not in"].includes(operator)) return "text";
	if (fieldtype === "Check") return "check";
	if (CHOICE_FIELDTYPES.has(fieldtype) || DATE_FIELDTYPES.has(fieldtype)) return "field";
	if (NUMBER_FIELDTYPES.has(fieldtype)) return "field";
	return TEXT_FIELDTYPES.has(fieldtype) ? "field" : "text";
}

/** A blank row for a field descriptor, pre-set to that fieldtype's default operator. */
export function blankFilter(field) {
	const operator = operatorsFor(field?.fieldtype)[0];
	return {
		fieldname: field?.fieldname || "",
		operator,
		value: operator === "between" ? [null, null] : null,
	};
}

function isBlank(value) {
	return value === null || value === undefined || value === "";
}

function conditionFor(row) {
	if (row.operator === "is set") return ["is", "set"];
	if (row.operator === "is not set") return ["is", "not set"];

	if (row.operator === "between") {
		const [from, to] = Array.isArray(row.value) ? row.value : [null, null];
		// A half-open range is still a useful filter; send it as a plain bound
		// rather than dropping the row the moment only one date is typed.
		if (!isBlank(from) && !isBlank(to)) return ["between", [from, to]];
		if (!isBlank(from)) return [">=", from];
		if (!isBlank(to)) return ["<=", to];
		return null;
	}

	if (isBlank(row.value)) return null;

	if (row.operator === "in" || row.operator === "not in") {
		const values = String(row.value)
			.split(",")
			.map((v) => v.trim())
			.filter(Boolean);
		return values.length ? [row.operator, values] : null;
	}

	if (row.operator === "like" || row.operator === "not like") {
		// Respect a wildcard the user typed themselves; wrap it otherwise.
		const value = String(row.value);
		return [row.operator, value.includes("%") ? value : `%${value}%`];
	}

	return [row.operator, row.value];
}

/**
 * Merge a tab's fixed filters with the user's rows into Frappe's list syntax.
 *
 * Returns the ARRAY form (`[[fieldname, operator, value], …]`) rather than the
 * object form: two rows may target the same field (a date range built from two
 * bounds being the obvious case), and an object would silently keep only the last.
 *
 * Rows with no value are dropped rather than sent as an empty match — a filter
 * being typed should not blank the list on the way.
 */
export function toFrappeFilters(baseFilters, rows) {
	const filters = [];

	for (const [fieldname, condition] of Object.entries(baseFilters || {})) {
		if (Array.isArray(condition)) filters.push([fieldname, ...condition]);
		else filters.push([fieldname, "=", condition]);
	}

	for (const row of rows || []) {
		if (!row.fieldname) continue;
		const condition = conditionFor(row);
		if (condition) filters.push([row.fieldname, ...condition]);
	}

	return filters;
}

/**
 * The free-text box, as Frappe or_filters: the term LIKE'd across every searchable
 * column. OR-ed among themselves, they still AND with the filters above — which is
 * what "search within this filtered list" has to mean.
 */
export function toSearchFilters(term, searchFields) {
	const needle = (term || "").trim();
	if (!needle || !searchFields?.length) return [];
	return searchFields.map((fieldname) => [fieldname, "like", `%${needle}%`]);
}

/** How many rows actually constrain the list — what the "Filters (N)" badge counts. */
export function activeFilterCount(rows) {
	return toFrappeFilters(null, rows).length;
}
