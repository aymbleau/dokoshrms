// Copyright (c) 2023, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Expense", {
	refresh(frm) {
		new frappe.ui.FileUploader({
			folder: frappe.boot.attachments_folder,
			doctype: frm.doctype,
			docname: frm.doc.name,
			frm: frm,
			fieldname: "receipt_html",
			wrapper: frm.get_field("receipt_html").$wrapper,
			make_attachments_public: false,
			restrictions: {
				allowed_file_types: ["image/*", "application/pdf"],
			},
			on_success: (file_doc, response) => {
				frm.set_value("receipt", file_doc.name)
			},
		});


		if (frm.doc.docstatus == 1) {
			frm.add_custom_button(__("Create an expense claim"), () => {
				frappe.model.open_mapped_doc({
					method: "hrms.hr.doctype.expense.expense.make_expense_claim",
					frm: frm,
					freeze_message: __("Creating Expense Claim ...")
				})
			})
		}
	},
});
