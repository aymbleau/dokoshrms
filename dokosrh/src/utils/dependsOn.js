// Conservative evaluation of a DocField's `depends_on` expression.
//
// Frappe's depends_on is arbitrary JavaScript ("eval:doc.status=='Open' && doc.x").
// We deliberately do NOT eval() it: DocFields are customisable per site, so eval
// here would turn a Customize Form permission into script execution in every
// viewer's browser.
//
// Instead we recognise the two forms that cover the overwhelming majority of HR
// doctypes and treat everything else as visible. Erring towards showing is the
// only safe direction — hiding a field we failed to parse would silently withhold
// data the reader is entitled to see.
//
// TODO: move this server-side into _record_sections, where frappe.safe_eval and
// the real doc are both available, and drop the client parse entirely.

const SIMPLE_EVAL = /^eval:\s*doc\.([a-z0-9_]+)\s*$/i;
const NEGATED_EVAL = /^eval:\s*!\s*doc\.([a-z0-9_]+)\s*$/i;
const BARE_FIELD = /^[a-z0-9_]+$/i;

export function isVisible(field, values) {
	const expression = (field?.depends_on || "").trim();
	if (!expression) return true;

	const negated = NEGATED_EVAL.exec(expression);
	if (negated) return !values?.[negated[1]];

	const simple = SIMPLE_EVAL.exec(expression);
	if (simple) return !!values?.[simple[1]];

	if (BARE_FIELD.test(expression)) return !!values?.[expression];

	return true; // unparseable — show it
}
