// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

// The PayFit connection is run from the HR Integrations page. This form keeps the
// mapping tables, which the page's settings dialog does not edit.

const HR_INTEGRATIONS = "hr-integrations";

frappe.ui.form.on("Payfit Connection", {
	setup(frm) {
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("account", "account_mappings", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("employee", "employee_mappings", () => ({
			filters: { company: frm.doc.company },
		}));
	},

	refresh(frm) {
		if (frm.is_new()) return;
		set_headline(frm);
		highlight_unmapped_accounts(frm);
		frm.add_custom_button(__("Open HR Integrations"), () =>
			frappe.set_route(HR_INTEGRATIONS, "payfit", { company: frm.doc.company }),
		).addClass("btn-primary");
	},
});

frappe.ui.form.on("Payfit Connection Employee", {
	employee(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "match_method", row.employee ? "Manual" : "");
	},
});

function set_headline(frm) {
	if (!frm.doc.last_health_status) return;
	const ok = frm.doc.last_health_status === "OK";
	// the success message lists every scope of the key: the Connection tab shows it
	const detail = ok
		? __("Checked {0}", [frappe.datetime.prettyDate(frm.doc.last_health_check)])
		: frm.doc.last_health_message;
	frm.dashboard.set_headline(
		`<span class="indicator ${ok ? "green" : "red"}">${
			ok ? __("Connected to PayFit") : __("PayFit connection error")
		}</span> <span class="text-muted">${frappe.utils.escape_html(detail || "")}</span>`,
	);
}

// an account still to map stands out in the grid
function highlight_unmapped_accounts(frm) {
	const grid = frm.get_field("account_mappings").grid;
	(grid.grid_rows || []).forEach((row) =>
		row.wrapper.toggleClass("text-warning", !row.doc.account),
	);
}
