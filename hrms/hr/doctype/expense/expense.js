// Copyright (c) 2023, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Expense", {
	refresh(frm) {
		if (!frm.doc.receipt) {
			frm.trigger("show_file_uploader");
		}

		// frm.add_custom_button(__("New"), () => {
		// 	if (frm.is_dirty()) {
		// 		frm.save(undefined, () => {
		// 			frappe.new_doc(frm.doctype, true);
		// 		});
		// 	} else {
		// 		frappe.new_doc(frm.doctype, true);
		// 	}
		// });

		if (frm.doc.docstatus == 1) {
			frm.add_custom_button(__("Create an expense claim"), () => {
				frappe.model.open_mapped_doc({
					method: "hrms.hr.doctype.expense.expense.make_expense_claim",
					frm: frm,
					freeze_message: __("Creating Expense Claim ...")
				})
			})
		}

		frm.trigger("show_file_preview");

		if (!frm.doc.employee && frappe.boot.user.employee) {
			frm.set_value("employee", frappe.boot.user.employee)
		}

		frm.trigger("recalc");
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
			allow_multiple: false,
			disable_file_browser: true,
			allow_web_link: false,
			on_success(file_doc, response) {
				frm.set_value("receipt", file_doc.file_url);
				frm.trigger("show_file_preview");
			},
		});
	},

	show_file_preview(frm) {
		if (frm.doc.receipt) {
			frm.events.preview_file(frm, frm.doc.receipt);
		}
	},

	preview_file(frm, file_url) {
		let $preview = "";

		if (frappe.utils.is_image_file(file_url)) {
			$preview = $(`<div class="img_preview">
				<img
					class="img-responsive"
					src="${frappe.utils.escape_html(file_url)}"
					onerror="${frm.toggle_display("receipt_preview", false)}"
				/>
			</div>`);
		} else if (frappe.utils.is_video_file(file_url)) {
			$preview = $(`<div class="img_preview">
				<video width="480" height="320" controls>
					<source src="${frappe.utils.escape_html(file_url)}">
					${__("Your browser does not support the video element.")}
				</video>
			</div>`);
		} else if (file_url.endsWith("pdf")) {
			$preview = $(`<div class="img_preview">
				<object style="background:#323639;" width="100%">
					<embed
						style="background:#323639;"
						width="100%"
						height="1190"
						src="${frappe.utils.escape_html(file_url)}" type="application/pdf"
					>
				</object>
			</div>`);
		} else if (file_url.endsWith("mp3")) {
			$preview = $(`<div class="img_preview">
				<audio width="480" height="60" controls>
					<source src="${frappe.utils.escape_html(file_url)}" type="audio/mpeg">
					${__("Your browser does not support the audio element.")}
				</audio >
			</div>`);
		}

		if ($preview) {
			$preview.prepend(`<div class="img_preview_label">${__("Preview")}</div>`);

			for (const fn of ["receipt_preview_desktop", "receipt_preview_mobile"]) {
				frm.toggle_display(fn, true);
				const $el = frm.get_field(fn)?.$wrapper;
				if ($el) {
					$el.html($preview.clone());
					if (fn === "receipt_preview_mobile") {
						$el.addClass("hidden-xs");
					}
				}
			}
		}
	},

	async recalc(frm) {
		return;

		/** @type {HTMLDivElement} */
		const el = $(frm.fields_dict.html_tax_summary.$wrapper).get(0);
		el.innerHTML = "";

		const tax_summary = {};
		for (const row of frm.doc.taxes) {
			const key = "1." + [row.expense_type, row.tax_rate].join(" @ ");
			if (!tax_summary[key]) {
				tax_summary[key] = {
					expense_type: row.expense_type || "",
					tax_rate: row.tax_rate || await get_vat_rate(frm, row.expense_type),
					rows: [],
				};
			}
			tax_summary[key].rows.push(row);
		}

		const keys = Object.keys(tax_summary).sort();

		for (const key of keys) {
			const ts = tax_summary[key];

			ts.gross_amount = ts.rows.reduce((acc, row) => acc + row.amount, 0); // TTC
			ts.net_amount = ts.gross_amount / (1 + (ts.tax_rate || 0) / 100); // HT
			ts.tax_amount = ts.gross_amount - ts.net_amount; // TVA
		}

		for (const key of keys) {
			const ts = tax_summary[key];
			const tax_rate_formatted = ts.tax_rate && frappe.format(ts.tax_rate, { fieldtype: "Percent" });
			const tax_amount_formatted = frappe.format(ts.tax_amount, { fieldtype: "Currency", options: "INR" });
			const net_amount_formatted = frappe.format(ts.net_amount, { fieldtype: "Currency", options: "INR" });
			const gross_amount_formatted = frappe.format(ts.gross_amount, { fieldtype: "Currency", options: "INR" });

			const tax_row = $(`
				<div class="row">
					<div class="col-xs-3">
						${ts.expense_type || ts.label || ""}
					</div>
					<div class="col-xs-1">
						${tax_rate_formatted || ""}
					</div>
					<div class="col-xs-2">
						${tax_amount_formatted}
					</div>
					<div class="col-xs-2">
						${net_amount_formatted}
					</div>
					<div class="col-xs-2">
						${gross_amount_formatted}
					</div>
				</div>
			`);
			el.appendChild(tax_row.get(0));
		}
	}
});

async function get_vat_rate(frm, expense_type) {
	if (!expense_type) return;
	const { message } = await frappe.call("hrms.hr.doctype.expense.expense.get_vat_rate", {
		expense_type,
		company: frm.doc.company,
	});
	return message.tax_rate;
}

async function update_row(frm, cdt, cdn) {
	const row = frappe.get_doc(cdt, cdn);
	const tax_rate = await get_vat_rate(frm, row.expense_type);
	frappe.model.set_value(cdt, cdn, "tax_rate", tax_rate);
	frm.trigger("recalc");
}

frappe.ui.form.on("Expense Tax Row", {
	taxes_add(frm, cdt, cdn) {
		frm.trigger("recalc");
	},

	taxes_remove(frm, cdt, cdn) {
		frm.trigger("recalc");
	},

	expense_type(frm, cdt, cdn) {
		update_row(frm, cdt, cdn);
	},

	gross_amount(frm, cdt, cdn) {
		update_row(frm, cdt, cdn);
	},
});
