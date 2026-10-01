frappe.listview_settings["Payfit Absence Sync"] = {
	get_indicator(doc) {
		const colors = { Synced: "green", Skipped: "gray", Failed: "red", Cancelled: "orange" };
		return [__(doc.status), colors[doc.status], `status,=,${doc.status}`];
	},
};
