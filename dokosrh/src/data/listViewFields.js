// What each doctype may be filtered, sorted and searched on, from
// hrms.api.dokosrh.get_list_view_fields.
//
// Cached per doctype for the session: this is meta, it does not change while
// someone walks an area's tab bar, and the search box needs it loaded before the
// first keystroke rather than on demand.
//
// Deliberately NOT createResource({ cache: … }): that returns one SHARED resource
// per cache key, so a tab switching its params would rewrite the entry belonging
// to the doctype it just left.
import { reactive } from "vue";
import { createResource } from "frappe-ui";

const cache = reactive({}); // doctype -> { fields, search_fields, title_field }
const inFlight = new Map(); // doctype -> Promise, so two tabs never fetch it twice
export const schemaLoading = reactive({});

export function listViewFields(doctype) {
	return cache[doctype] ?? null;
}

export function isSchemaLoading(doctype) {
	return !!schemaLoading[doctype];
}

export async function fetchListViewFields(doctype) {
	if (!doctype) return null;
	if (cache[doctype]) return cache[doctype];
	if (inFlight.has(doctype)) return inFlight.get(doctype);

	schemaLoading[doctype] = true;
	const request = createResource({ url: "hrms.api.dokosrh.get_list_view_fields" })
		.submit({ doctype })
		.then((payload) => {
			cache[doctype] = payload;
			return payload;
		})
		// A doctype whose schema cannot be read still lists fine — it just loses
		// the filter picker and the search box. Never break the tab over it.
		.catch(() => null)
		.finally(() => {
			schemaLoading[doctype] = false;
			inFlight.delete(doctype);
		});

	inFlight.set(doctype, request);
	return request;
}
