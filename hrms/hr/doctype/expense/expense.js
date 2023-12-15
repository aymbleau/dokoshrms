// Copyright (c) 2023, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Expense", {
	refresh(frm) {
		frm.trigger("show_file_uploader")

		if (frm.doc.docstatus == 1) {
			frm.add_custom_button(__("Create an expense claim"), () => {
				frappe.model.open_mapped_doc({
					method: "hrms.hr.doctype.expense.expense.make_expense_claim",
					frm: frm,
					freeze_message: __("Creating Expense Claim ...")
				})
			})
		}

		frm.trigger("show_file_preview")

		if (!frm.doc.employee && frappe.boot.user.employee) {
			frm.set_value("employee", frappe.boot.user.employee)
		}
	},

	show_file_uploader(frm) {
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
				frm.trigger("show_file_preview")
			},
		});
	},

	show_file_preview(frm) {
		if (frm.doc.receipt) {
			frappe.model.with_doc("File", frm.doc.receipt).then(() => {
				const file_doc = frappe.get_doc("File", frm.doc.receipt)
				frm.events.preview_file(frm, file_doc)
			});
		}
	},

	preview_file(frm, file_doc) {
		let $preview = "";
		let file_extension = file_doc.file_type.toLowerCase();

		if (frappe.utils.is_image_file(file_doc.file_url)) {
			$preview = $(`<div class="img_preview">
				<img
					class="img-responsive"
					src="${frappe.utils.escape_html(file_doc.file_url)}"
					onerror="${frm.toggle_display("receipt_preview", false)}"
				/>
			</div>`);
		} else if (frappe.utils.is_video_file(file_doc.file_url)) {
			$preview = $(`<div class="img_preview">
				<video width="480" height="320" controls>
					<source src="${frappe.utils.escape_html(file_doc.file_url)}">
					${__("Your browser does not support the video element.")}
				</video>
			</div>`);
		} else if (file_extension === "pdf") {
			$preview = $(`<div class="img_preview">
				<object style="background:#323639;" width="100%">
					<embed
						style="background:#323639;"
						width="100%"
						height="1190"
						src="${frappe.utils.escape_html(file_doc.file_url)}" type="application/pdf"
					>
				</object>
			</div>`);
		} else if (file_extension === "mp3") {
			$preview = $(`<div class="img_preview">
				<audio width="480" height="60" controls>
					<source src="${frappe.utils.escape_html(file_doc.file_url)}" type="audio/mpeg">
					${__("Your browser does not support the audio element.")}
				</audio >
			</div>`);
		}

		if ($preview) {
			frm.toggle_display("receipt_preview", true);
			frm.get_field("receipt_preview").$wrapper.html($preview);
		}
	},
});
