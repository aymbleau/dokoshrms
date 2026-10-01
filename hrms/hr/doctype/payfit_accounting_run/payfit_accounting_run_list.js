frappe.listview_settings["Payfit Accounting Run"] = {
	get_indicator(doc) {
		const colors = { Draft: "orange", Submitted: "green", Cancelled: "red" };
		return [__(doc.status), colors[doc.status], `status,=,${doc.status}`];
	},
};
