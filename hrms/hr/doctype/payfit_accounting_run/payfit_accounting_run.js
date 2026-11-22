// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Payfit Accounting Run", {
	refresh(frm) {
		frm.disable_save();
		if (frm.doc.status === "Draft" && frm.doc.journal_entry) {
			frm.add_custom_button(__("Submit Journal Entry"), () => {
				frappe.confirm(
					__("Submit journal entry {0}?", [frm.doc.journal_entry.bold()]),
					() =>
						frappe
							.call({
								method: "hrms.regional.france.integrations.payfit.api.submit_journal_entry",
								args: { run: frm.doc.name },
								freeze: true,
							})
							.then(() => frm.reload_doc()),
				);
			}).addClass("btn-primary");
		}
		frm.add_custom_button(__("PayFit Connection"), () =>
			frappe.set_route("Form", "Payfit Connection", frm.doc.company),
		);
	},
});
