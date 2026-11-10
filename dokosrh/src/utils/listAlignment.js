const NUMERIC_TYPES = new Set([
	"currency",
	"decimal",
	"float",
	"int",
	"integer",
	"number",
	"percent",
	"quantity",
	"duration",
]);

/** Align number-like list columns and their headers to the end edge. */
export function isEndAlignedColumn(column) {
	if (column?.align) return column.align === "end" || column.align === "right";
	const type = String(column?.type || column?.fieldtype || column?.field_type || "").toLowerCase();
	return NUMERIC_TYPES.has(type);
}

export function listColumnAlignmentClass(column) {
	return isEndAlignedColumn(column) ? "justify-end text-right" : "";
}
