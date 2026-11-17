// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Training Request", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status !== "Open") return;

		frappe
			.xcall("hrms.hr.doctype.training_request.training_request.can_decide_request", {
				name: frm.doc.name,
			})
			.then((allowed) => {
				if (!allowed) return;
				frm.add_custom_button(__("Approve"), () => frm.trigger("approve"), __("Decision"));
				frm.add_custom_button(__("Reject"), () => frm.trigger("reject"), __("Decision"));
			});
	},

	approve(frm) {
		frm.events.decide(frm, 1);
	},

	reject(frm) {
		frappe.prompt(
			{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason") },
			({ reason }) => frm.events.decide(frm, 0, reason),
			__("Reject this request?"),
			__("Reject"),
		);
	},

	decide(frm, approve, reason) {
		frappe
			.xcall("hrms.hr.doctype.training_request.training_request.decide", {
				name: frm.doc.name,
				approve,
				reason,
			})
			.then(() => frm.reload_doc());
	},
});
