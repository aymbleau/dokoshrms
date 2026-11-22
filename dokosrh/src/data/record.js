// Resources for the generic record page. Module singletons, like the other
// data/*.js modules — RecordPage is only ever mounted once at a time.
import { createResource } from "frappe-ui";

export const recordResource = createResource({ url: "hrms.api.dokosrh.get_record" });
export const recordFigures = createResource({ url: "hrms.api.dokosrh.get_record_figures" });
export const saveRecord = createResource({ url: "hrms.api.dokosrh.save_area_doc" });

// Fetch both in parallel; figures are optional decoration, so a failure there must
// not blank the page. `get_record_figures` returns {} for uncurated doctypes.
export function fetchRecord(doctype, name) {
	recordResource.fetch({ doctype, name });
	recordFigures.data = null;
	if (doctype !== "Training Event") recordFigures.fetch({ doctype, name }).catch(() => {});
}
