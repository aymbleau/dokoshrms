// The filter model behind the area list tabs.
//
// A filter row is `{ fieldname, operator, value }` — the shape ListFilterBar
// edits. This module owns everything that is not presentation: which operators a
// fieldtype accepts, how they read in the UI, and how a set of rows becomes
// Frappe's list-filter syntax.
//
// Filters are evaluated SERVER-side (they go into frappe.client.get_list), not on
// the rows already loaded: a tab shows at most `pageLength` rows, so filtering
// client-side would only ever search the first page.

// Frappe comparison operators, sent verbatim. "is set" / "is not set" are the two
// exceptions: they are rewritten into Frappe's ["is", …] form on the way out.
const TEXT_OPERATORS = ["like", "not like", "=", "!=", "is set", "is not set"];
const CHOICE_OPERATORS = ["=", "!=", "is set", "is not set"];
const NUMBER_OPERATORS = ["=", "!=", ">", "<", ">=", "<="];
const DATE_OPERATORS = ["=", ">", "<", ">=", "<=", "is set", "is not set"];
const CHECK_OPERATORS = ["="];

const NUMBER_FIELDTYPES = new Set(["Int", "Float", "Currency", "Percent"]);
const DATE_FIELDTYPES = new Set(["Date", "Datetime", "Time"]);
const CHOICE_FIELDTYPES = new Set(["Select", "Link", "Dynamic Link"]);

/** Operators offered for a fieldtype, most useful first. */
export function operatorsFor(fieldtype) {
	if (fieldtype === "Check") return CHECK_OPERATORS;
	if (NUMBER_FIELDTYPES.has(fieldtype)) return NUMBER_OPERATORS;
	if (DATE_FIELDTYPES.has(fieldtype)) return DATE_OPERATORS;
	// Link and Select match a whole value, so "contains" would only mislead.
	if (CHOICE_FIELDTYPES.has(fieldtype)) return CHOICE_OPERATORS;
	return TEXT_OPERATORS;
}

/** How an operator reads for this fieldtype ("is after" for a date, "greater than" otherwise). */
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
		case ">":
			return chronological ? __("is after") : __("is greater than");
		case "<":
			return chronological ? __("is before") : __("is less than");
		case ">=":
			return chronological ? __("is on or after") : __("is at least");
		case "<=":
			return chronological ? __("is on or before") : __("is at most");
		case "is set":
			return __("is set");
		case "is not set":
			return __("is empty");
		default:
			return operator;
	}
}

/** "is set" / "is not set" are complete on their own — no value control for them. */
export function needsValue(operator) {
	return operator !== "is set" && operator !== "is not set";
}

/** A blank row for a field descriptor, pre-set to that fieldtype's first operator. */
export function blankFilter(field) {
	return {
		fieldname: field?.fieldname || "",
		operator: operatorsFor(field?.fieldtype)[0],
		value: null,
	};
}

function isBlank(value) {
	return value === null || value === undefined || value === "";
}

/**
 * Merge a tab's fixed filters with the user's rows into Frappe's list syntax.
 *
 * Returns the ARRAY form (`[[fieldname, operator, value], …]`) rather than the
 * object form: two rows may target the same field (a date range being the obvious
 * case), and an object would silently keep only the last one.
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
		if (row.operator === "is set") {
			filters.push([row.fieldname, "is", "set"]);
			continue;
		}
		if (row.operator === "is not set") {
			filters.push([row.fieldname, "is", "not set"]);
			continue;
		}
		if (isBlank(row.value)) continue;
		if (row.operator === "like" || row.operator === "not like") {
			filters.push([row.fieldname, row.operator, `%${row.value}%`]);
			continue;
		}
		filters.push([row.fieldname, row.operator, row.value]);
	}

	return filters;
}

/** How many rows actually constrain the list — what the "Filters (N)" badge counts. */
export function activeFilterCount(rows) {
	return toFrappeFilters(null, rows).length;
}
