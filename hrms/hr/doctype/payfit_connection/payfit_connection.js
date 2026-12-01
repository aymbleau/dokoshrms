// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

const PAYFIT_API = "hrms.regional.france.integrations.payfit.api";

const STEP_STATUS = {
	done: { label: __("Done"), color: "green" },
	todo: { label: __("To do"), color: "gray" },
	warning: { label: __("Needs attention"), color: "orange" },
	optional: { label: __("Optional"), color: "gray" },
};
const RUN_STATUS = { Draft: "orange", Submitted: "green", Cancelled: "red" };
const DOCSTATUS = {
	0: { label: __("Draft"), color: "orange" },
	1: { label: __("Submitted"), color: "green" },
	2: { label: __("Cancelled"), color: "red" },
};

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

	onload(frm) {
		frappe.realtime.off("payfit_leave_sync");
		frappe.realtime.on("payfit_leave_sync", (data) => {
			if (data.company !== frm.doc.company) return;
			if (data.error) {
				frappe.msgprint({ title: __("PayFit"), message: data.error, indicator: "red" });
			} else {
				frappe.show_alert({
					message: __("Leaves synchronised: {0}", [data.message]),
					indicator: "green",
				});
			}
			frm.reload_doc();
		});
	},

	refresh(frm) {
		inject_styles();
		if (frm.is_new()) {
			frm.get_field("overview_html").$wrapper.html(
				`<p class="text-muted">${__(
					"Choose the company and save to start the setup.",
				)}</p>`,
			);
			return;
		}
		set_headline(frm);
		add_buttons(frm);
		render_overview(frm);
		highlight_unmapped_accounts(frm);
	},
});

frappe.ui.form.on("Payfit Connection Employee", {
	employee(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "match_method", row.employee ? "Manual" : "");
	},
});

// ---------------------------------------------------------------------------
// actions
// ---------------------------------------------------------------------------

function add_buttons(frm) {
	frm.add_custom_button(
		__("Test Connection"),
		() => run_action(frm, "test_connection"),
		__("Setup"),
	);
	if (!frm.doc.company_id) return;

	frm.add_custom_button(
		__("Load Accounts from PayFit"),
		() =>
			run_action(frm, "load_accounts", (r) =>
				__("{0} accounts added, {1} still to map", [r.added, r.unmapped]),
			),
		__("Setup"),
	);
	frm.add_custom_button(
		__("Fetch Employees from PayFit"),
		() =>
			run_action(frm, "fetch_employees", (r) =>
				__("{0} of {1} contracts linked to an employee", [r.matched, r.total]),
			),
		__("Setup"),
	);
	frm.add_custom_button(
		__("Fetch Absence Types"),
		() =>
			run_action(frm, "fetch_absence_types", (r) =>
				__("{0} absence types added, {1} still to map", [r.added, r.unmapped]),
			),
		__("Setup"),
	);

	if (frm.doc.enable_leave_sync) {
		frm.add_custom_button(
			__("Synchronise Leaves Now"),
			() => new PayfitSyncDialog(frm).show(),
			__("Leaves"),
		);
	}
	frm.add_custom_button(__("Accounting Runs"), () =>
		frappe.set_route("List", "Payfit Accounting Run", { company: frm.doc.company }),
	);
	frm.add_custom_button(
		__("Generate Payroll Entry"),
		() => new PayfitMonthPicker(frm).show(),
		null,
		"primary",
	);
}

function ensure_saved(frm) {
	return frm.is_dirty() ? frm.save() : Promise.resolve();
}

function run_action(frm, method, describe) {
	ensure_saved(frm).then(() =>
		frappe
			.call({
				method: `${PAYFIT_API}.${method}`,
				args: { company: frm.doc.company },
				freeze: true,
			})
			.then((r) => {
				const result = r.message || {};
				if (method === "test_connection") {
					frappe.show_alert({
						message: result.message,
						indicator: result.status === "OK" ? "green" : "red",
					});
				} else if (describe) {
					frappe.show_alert({ message: describe(result), indicator: "green" });
				}
				frm.reload_doc();
			}),
	);
}

// ---------------------------------------------------------------------------
// overview
// ---------------------------------------------------------------------------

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

function highlight_unmapped_accounts(frm) {
	const grid = frm.get_field("account_mappings").grid;
	(grid.grid_rows || []).forEach((row) =>
		row.wrapper.toggleClass("payfit-unmapped", !row.doc.account),
	);
}

function render_overview(frm) {
	const $wrapper = frm.get_field("overview_html").$wrapper;
	frappe
		.call({ method: `${PAYFIT_API}.get_overview`, args: { company: frm.doc.company } })
		.then((r) => {
			const data = r.message;
			$wrapper.html(`
			<div class="payfit-overview">
				${render_steps(data.setup)}
				${render_kpis(data)}
				${render_runs(data)}
				${render_failures(data)}
			</div>`);
			$wrapper
				.find("[data-tab]")
				.on("click", (e) => go_to_tab(frm, $(e.currentTarget).data("tab")));
			$wrapper
				.find("[data-action=sync]")
				.on("click", () => new PayfitSyncDialog(frm).show());
		});
}

function go_to_tab(frm, fieldname) {
	const tab = (frm.layout.tabs || []).find((t) => t.df.fieldname === fieldname);
	if (tab) {
		tab.set_active();
		window.scrollTo({ top: 0 });
	}
}

function pill(label, color) {
	return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(label)}</span>`;
}

function render_steps(steps) {
	const items = steps
		.map((step, i) => {
			const status = STEP_STATUS[step.status];
			return `<li class="payfit-step payfit-step--${step.status}">
				<span class="payfit-step__number" aria-hidden="true">${i + 1}</span>
				<div class="payfit-step__body">
					<button type="button" class="payfit-step__label" data-tab="${step.tab}">
						${frappe.utils.escape_html(step.label)}
					</button>
					<div class="payfit-step__detail">${frappe.utils.escape_html(step.detail || "")}</div>
					${pill(status.label, status.color)}
				</div>
			</li>`;
		})
		.join("");
	return `<section aria-labelledby="payfit-setup-title">
		<h4 id="payfit-setup-title" class="payfit-title">${__("Setup")}</h4>
		<ol class="payfit-steps">${items}</ol>
	</section>`;
}

function kpi(label, value, hint) {
	return `<div class="payfit-kpi">
		<div class="payfit-kpi__label">${label}</div>
		<div class="payfit-kpi__value">${value}</div>
		<div class="payfit-kpi__hint">${hint || ""}</div>
	</div>`;
}

function render_kpis(data) {
	const last = data.kpis.last_run;
	const leaves_hint = data.leave_sync_enabled
		? data.last_leave_sync
			? __("Last run {0}", [frappe.datetime.comment_when(data.last_leave_sync)])
			: __("Not run yet")
		: __("Synchronisation disabled");
	return `<section aria-label="${__("Key figures")}" class="payfit-kpis">
		${kpi(
			__("Last payroll booked"),
			last ? frappe.utils.escape_html(format_month(last.period_start)) : "—",
			last ? pill(__(last.status), RUN_STATUS[last.status]) : __("Nothing generated yet"),
		)}
		${kpi(
			__("Payroll this year"),
			format_currency(data.kpis.ytd_total, data.currency),
			__("Total debit of the generated entries"),
		)}
		${kpi(
			__("Leaves synchronised"),
			data.kpis.leaves_synced,
			__("Last 30 days") + " · " + leaves_hint,
		)}
		${kpi(
			__("Absences in error"),
			never_synced(data) ? "—" : data.kpis.absences_failed,
			failures_hint(data),
		)}
	</section>`;
}

function never_synced(data) {
	return !data.last_leave_sync && !data.kpis.absences_failed;
}

function failures_hint(data) {
	if (data.kpis.absences_failed) return pill(__("To review"), "red");
	return never_synced(data) ? __("Not run yet") : pill(__("None"), "green");
}

function render_runs(data) {
	const header = `<h4 class="payfit-title" id="payfit-runs-title">${__(
		"Payroll entries — last 12 months",
	)}</h4>`;
	if (!data.runs.length) {
		return `<section aria-labelledby="payfit-runs-title">${header}
			<p class="text-muted">${__("No payroll entry has been generated from PayFit yet.")}</p></section>`;
	}
	const rows = data.runs
		.map((run) => {
			const ps = run.payroll_summary
				? `${link("Payroll Summary", run.payroll_summary)} ${pill(
						DOCSTATUS[run.payroll_summary_docstatus]?.label || "",
						DOCSTATUS[run.payroll_summary_docstatus]?.color || "gray",
					)}`
				: "—";
			return `<tr>
				<th scope="row">${link("Payfit Accounting Run", run.name, format_month(run.period_start))}</th>
				<td>${run.journal_entry ? link("Journal Entry", run.journal_entry) : "—"} ${pill(
					__(run.status),
					RUN_STATUS[run.status],
				)}</td>
				<td class="text-right">${format_currency(run.total_debit, data.currency)}</td>
				<td class="text-right">${run.line_count || 0}</td>
				<td class="text-right">${run.employee_count || 0}</td>
				<td>${ps}</td>
				<td>${frappe.utils.escape_html(
					run.owner_name || "",
				)}<br><span class="text-muted">${frappe.datetime.str_to_user(
					run.creation,
				)}</span></td>
			</tr>`;
		})
		.join("");
	return `<section aria-labelledby="payfit-runs-title">${header}
		<div class="table-responsive"><table class="table table-bordered payfit-table">
			<thead><tr>
				<th scope="col">${__("Month")}</th>
				<th scope="col">${__("Journal Entry")}</th>
				<th scope="col" class="text-right">${__("Total Debit")}</th>
				<th scope="col" class="text-right">${__("Lines")}</th>
				<th scope="col" class="text-right">${__("Employees")}</th>
				<th scope="col">${__("Payroll Summary")}</th>
				<th scope="col">${__("Generated by")}</th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table></div>
	</section>`;
}

function render_failures(data) {
	if (!data.leave_sync_enabled && !data.failures.length) return "";
	const header = `<div class="payfit-section-header">
		<h4 class="payfit-title" id="payfit-failures-title">${__("Leaves to review")}</h4>
		${
			data.leave_sync_enabled
				? `<button type="button" class="btn btn-xs btn-default" data-action="sync">${
						data.last_leave_sync ? __("Synchronise Again") : __("Synchronise")
					}</button>`
				: ""
		}
	</div>`;
	if (!data.failures.length) {
		return `<section aria-labelledby="payfit-failures-title">${header}
			<p class="text-muted">${
				data.last_leave_sync
					? __("No absence is in error.")
					: __("The leaves have not been synchronised yet.")
			}</p></section>`;
	}
	const items = data.failures
		.map(
			(row) => `<li>
				${link("Payfit Absence Sync", row.name, row.employee_name || row.employee || row.name)}
				<span class="text-muted">${frappe.datetime.str_to_user(
					row.from_date,
				)} → ${frappe.datetime.str_to_user(row.to_date)} · ${frappe.utils.escape_html(
					row.payfit_type || "",
				)}</span>
				<div class="payfit-error">${frappe.utils.escape_html(row.error || "")}</div>
			</li>`,
		)
		.join("");
	return `<section aria-labelledby="payfit-failures-title">${header}
		<ul class="payfit-failures">${items}</ul>
		<a href="/app/payfit-absence-sync?status=Failed">${__("See all")}</a>
	</section>`;
}

// moment is bundled without its locales, so its month names are always English
function month_label(year, month, options = { month: "long", year: "numeric" }) {
	const locale = (frappe.boot.lang || "en").replace("_", "-");
	return new Intl.DateTimeFormat(locale, options).format(new Date(year, month - 1, 1));
}

function format_month(date) {
	const [year, month] = date.split("-").map(Number);
	return month_label(year, month);
}

function link(doctype, name, label) {
	return `<a href="/app/${frappe.router.slug(doctype)}/${encodeURIComponent(
		name,
	)}">${frappe.utils.escape_html(label || name)}</a>`;
}

// ---------------------------------------------------------------------------
// leave synchronisation
// ---------------------------------------------------------------------------

class PayfitSyncDialog {
	constructor(frm) {
		this.frm = frm;
		this.start = frm.doc.leave_sync_from_date;
		this.periods = this.get_periods();
	}

	// the same periods as absences.default_window
	get_periods() {
		const today = frappe.datetime.get_today();
		const to = frappe.datetime.add_days(today, 365);
		const rolling = frappe.datetime.add_days(today, -90);
		const periods = [
			{
				value: "rolling",
				label: __("Last 90 days and coming year"),
				from: this.start > rolling ? this.start : rolling,
				to,
			},
		];
		if (this.start && this.start < rolling) {
			periods.push({
				value: "start",
				label: __("Since {0}", [frappe.datetime.str_to_user(this.start)]),
				from: this.start,
				to,
			});
		}
		return periods;
	}

	get_default() {
		const start = this.periods.find((period) => period.value === "start");
		return (!this.frm.doc.last_leave_sync && start) || this.periods[0];
	}

	show() {
		const period = this.get_default();
		const onchange = () => this.on_dates_change();
		this.dialog = new frappe.ui.Dialog({
			title: __("Synchronise PayFit Leaves"),
			fields: [
				{ fieldname: "period", fieldtype: "HTML" },
				{ fieldtype: "Section Break", hide_border: 1 },
				{
					fieldname: "from_date",
					fieldtype: "Date",
					label: __("From Date"),
					default: period.from,
					onchange,
				},
				{ fieldtype: "Column Break" },
				{
					fieldname: "to_date",
					fieldtype: "Date",
					label: __("To Date"),
					default: period.to,
					onchange,
				},
				{ fieldtype: "Section Break", hide_border: 1 },
				{ fieldname: "summary", fieldtype: "HTML" },
			],
			primary_action_label: __("Synchronise"),
			primary_action: (values) => this.run(values),
			secondary_action_label: __("Cancel"),
			secondary_action: () => this.dialog.hide(),
		});
		this.add_periods(period);
		this.dialog.fields_dict.summary.$wrapper.html(this.summary_html());
		this.dialog.show();
		this.on_dates_change();
	}

	add_periods(selected) {
		this.tabs = new frappe.ui.TabButtons({
			label: __("Period"),
			options: [...this.periods, { value: "custom", label: __("Custom period") }],
			value: selected.value,
			on_change: (value) => this.pick(value),
		});
		this.dialog.fields_dict.period.$wrapper.append(this.tabs.$el);
	}

	summary_html() {
		const effects = [
			["plus", __("Creates and submits the leaves approved in PayFit.")],
			["pencil", __("Cancels and amends the leaves that changed in PayFit.")],
			["x", __("Cancels in Dokos the leaves deleted in PayFit.")],
		];
		const items = effects
			.map(([icon, text]) => `<li>${frappe.utils.icon(icon, "sm")}<span>${text}</span></li>`)
			.join("");
		return `<p class="payfit-sync__hint" aria-live="polite"></p>
			<div class="payfit-sync__effects">
				<h5>${__("What the synchronisation does")}</h5>
				<ul>${items}</ul>
			</div>`;
	}

	pick(value) {
		const period = this.periods.find((item) => item.value === value);
		if (period) this.dialog.set_values({ from_date: period.from, to_date: period.to });
	}

	on_dates_change() {
		// the default dates trigger it while the dialog is still built
		if (!this.tabs) return;
		const from = this.dialog.get_value("from_date");
		const to = this.dialog.get_value("to_date");
		const period = this.periods.find((item) => item.from === from && item.to === to);
		this.tabs.set_value(period ? period.value : "custom", { silent: true });

		const error = this.get_error(from, to);
		this.dialog.$wrapper
			.find(".payfit-sync__hint")
			.toggleClass("text-danger", Boolean(error))
			.text(error || this.get_hint(from, to));
		this.dialog.get_primary_btn().prop("disabled", Boolean(error));
	}

	get_error(from, to) {
		if (!from || !to) return __("Choose both dates.");
		if (from > to) return __("The start date must be before the end date");
	}

	get_hint(from, to) {
		if (this.start && from < this.start) {
			return __("Absences that end before {0} are never imported.", [
				frappe.datetime.str_to_user(this.start),
			]);
		}
		return __("Absences from {0} to {1}.", [
			frappe.datetime.str_to_user(from),
			frappe.datetime.str_to_user(to),
		]);
	}

	run({ from_date, to_date }) {
		return frappe
			.call({
				method: `${PAYFIT_API}.sync_leaves`,
				args: { company: this.frm.doc.company, from_date, to_date },
				btn: this.dialog.get_primary_btn(),
			})
			.then(() => {
				this.dialog.hide();
				frappe.show_alert({
					message: __("Synchronisation started, you will be notified when it ends"),
					indicator: "blue",
				});
			});
	}
}

// ---------------------------------------------------------------------------
// month picker
// ---------------------------------------------------------------------------

class PayfitMonthPicker {
	constructor(frm) {
		this.frm = frm;
		const previous = moment().subtract(1, "month");
		this.current = { year: moment().year(), month: moment().month() + 1 };
		this.year = previous.year();
		this.selected = { year: previous.year(), month: previous.month() + 1 };
		this.runs = {};
	}

	show() {
		this.dialog = new frappe.ui.Dialog({
			title: __("Generate Payroll Entry"),
			fields: [{ fieldtype: "HTML", fieldname: "picker" }],
			primary_action_label: __("Generate"),
			primary_action: () => this.confirm(),
		});
		this.$picker = this.dialog.fields_dict.picker.$wrapper;
		this.dialog.show();
		this.load(this.year);
	}

	load(year) {
		this.year = year;
		frappe
			.call({
				method: `${PAYFIT_API}.get_runs`,
				args: { company: this.frm.doc.company, year },
			})
			.then((r) => {
				this.runs = r.message || {};
				this.render();
			});
	}

	is_future(month) {
		return (
			this.year > this.current.year ||
			(this.year === this.current.year && month > this.current.month)
		);
	}

	is_selected(month) {
		return this.selected.year === this.year && this.selected.month === month;
	}

	render() {
		const months = Array.from({ length: 12 }, (_, i) => i + 1);
		const tiles = months
			.map((month) => {
				const name = month_label(this.year, month, { month: "long" });
				const run = this.runs[month];
				const selected = this.is_selected(month);
				const status = run
					? `<span class="indicator-pill ${RUN_STATUS[run.status]}">${__(
							run.status,
						)}</span>`
					: `<span class="payfit-month__empty">${__("Not generated")}</span>`;
				return `<button type="button" class="payfit-month${
					selected ? " payfit-month--selected" : ""
				}"
					data-month="${month}" aria-pressed="${selected}" tabindex="${selected ? 0 : -1}"
					${this.is_future(month) ? "disabled" : ""}>
					<span class="payfit-month__name">${frappe.utils.escape_html(name)}</span>
					${status}
				</button>`;
			})
			.join("");

		this.$picker.html(`
			<div class="payfit-picker">
				<div class="payfit-picker__header">
					<button type="button" class="btn btn-default btn-sm" data-nav="-1" aria-label="${__(
						"Previous year",
					)}">${frappe.utils.icon("chevron-left", "sm")}</button>
					<h4 class="payfit-picker__year" aria-live="polite">${this.year}</h4>
					<button type="button" class="btn btn-default btn-sm" data-nav="1" aria-label="${__("Next year")}"
						${this.year >= this.current.year ? "disabled" : ""}>${frappe.utils.icon(
							"chevron-right",
							"sm",
						)}</button>
				</div>
				<div class="payfit-picker__grid" role="group" aria-label="${__("Months of {0}", [this.year])}">
					${tiles}
				</div>
				<p class="payfit-picker__summary text-muted" aria-live="polite"></p>
			</div>`);

		this.$picker
			.find("[data-nav]")
			.on("click", (e) => this.load(this.year + Number($(e.currentTarget).data("nav"))));
		this.$picker
			.find(".payfit-month")
			.on("click", (e) => this.select(Number($(e.currentTarget).data("month"))));
		this.$picker.find(".payfit-picker__grid").on("keydown", (e) => this.on_keydown(e));
		// keep a focusable tile when the selection belongs to another year
		if (!this.$picker.find(".payfit-month[tabindex=0]").length) {
			this.$picker.find(".payfit-month:not([disabled])").first().attr("tabindex", 0);
		}
		this.update_summary();
	}

	select(month, focus = false) {
		if (month < 1 || month > 12 || this.is_future(month)) return;
		this.selected = { year: this.year, month };
		this.$picker.find(".payfit-month").each((_, el) => {
			const is_selected = Number(el.dataset.month) === month;
			el.classList.toggle("payfit-month--selected", is_selected);
			el.setAttribute("aria-pressed", is_selected);
			el.tabIndex = is_selected ? 0 : -1;
			if (is_selected && focus) el.focus();
		});
		this.update_summary();
	}

	on_keydown(e) {
		const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3 };
		if (!(e.key in moves)) return;
		e.preventDefault();
		const from = Number(document.activeElement?.dataset?.month) || this.selected.month;
		this.select(from + moves[e.key], true);
	}

	selected_run() {
		return this.selected.year === this.year ? this.runs[this.selected.month] : null;
	}

	update_summary() {
		const label = month_label(this.selected.year, this.selected.month);
		const run = this.selected.year === this.year ? this.runs[this.selected.month] : null;
		let text, action;
		if (run && run.status !== "Cancelled") {
			text = __("The payroll of {0} is already booked in {1}.", [
				label,
				run.journal_entry || run.name,
			]);
			action = __("Open");
		} else if (run) {
			text = __("The entry of {0} was cancelled. A new one will be fetched from PayFit.", [
				label,
			]);
			action = __("Regenerate");
		} else {
			text = __(
				"The payroll of {0} will be fetched from PayFit as a draft journal entry and a payroll summary.",
				[label],
			);
			action = __("Generate");
		}
		this.$picker.find(".payfit-picker__summary").text(text);
		this.dialog.set_primary_action(action, () => this.confirm());
	}

	confirm() {
		const run = this.selected_run();
		if (run && run.status !== "Cancelled") {
			this.dialog.hide();
			frappe.set_route("Form", "Payfit Accounting Run", run.name);
			return;
		}
		frappe
			.call({
				method: `${PAYFIT_API}.create_accounting_run`,
				args: {
					company: this.frm.doc.company,
					year: this.selected.year,
					month: this.selected.month,
				},
				freeze: true,
				freeze_message: __("Fetching the payroll from PayFit…"),
			})
			.then((r) => {
				this.dialog.hide();
				frappe.show_alert({ message: __("Payroll entry generated"), indicator: "green" });
				frappe.set_route("Form", "Payfit Accounting Run", r.message);
			});
	}
}

// ---------------------------------------------------------------------------
// styles
// ---------------------------------------------------------------------------

function inject_styles() {
	frappe.dom.set_style(
		`
		.payfit-overview section { margin-bottom: var(--margin-xl, 24px); }
		.payfit-title { font-size: var(--text-lg); font-weight: 600; margin: 0 0 var(--margin-sm, 8px); }
		.payfit-section-header { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
		.payfit-steps { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px;
			grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
		.payfit-step { display: flex; align-items: flex-start; gap: 10px; padding: 12px;
			border: 1px solid var(--border-color); border-radius: var(--border-radius-md, 8px); background: var(--card-bg, var(--fg-color)); }
		.payfit-step__number { flex: none; width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center;
			font-weight: 600; background: var(--subtle-fg, var(--control-bg)); color: var(--text-color); }
		.payfit-step--done .payfit-step__number { background: var(--bg-green); color: var(--text-on-green); }
		.payfit-step--warning .payfit-step__number { background: var(--bg-orange); color: var(--text-on-orange); }
		.payfit-step__body { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
		.payfit-step__label { padding: 0; border: 0; background: none; font-weight: 600; color: var(--text-color); text-align: left; }
		.payfit-step__label:hover { text-decoration: underline; }
		.payfit-step__label:focus-visible { outline: var(--focus-outline-default); outline-offset: 2px; }
		.payfit-step__detail { color: var(--text-muted); font-size: var(--text-sm); overflow-wrap: anywhere; }
		.payfit-kpis { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
		.payfit-kpi { padding: 12px; border: 1px solid var(--border-color); border-radius: var(--border-radius-md, 8px); }
		.payfit-kpi__label { color: var(--text-muted); font-size: var(--text-sm); }
		.payfit-kpi__value { font-size: var(--text-2xl, 20px); font-weight: 600; color: var(--text-color); }
		.payfit-kpi__hint { color: var(--text-muted); font-size: var(--text-xs); }
		.payfit-table th[scope=row] { font-weight: 500; }
		.payfit-failures { padding-left: 18px; }
		.payfit-error { color: var(--text-muted); font-size: var(--text-sm); }
		.payfit-unmapped .static-area, .payfit-unmapped .field-area { background: var(--bg-orange); }
		.payfit-sync__hint { margin: 0 0 12px; color: var(--ink-gray-6); font-size: var(--text-sm); }
		.payfit-sync__hint.text-danger { color: var(--ink-red-8) !important; }
		.payfit-sync__effects { padding: 12px 16px; border-radius: var(--radius-md); background: var(--surface-gray-1); }
		.payfit-sync__effects h5 { margin: 0 0 8px; font-size: var(--text-base); font-weight: 500; color: var(--ink-gray-8); }
		.payfit-sync__effects ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
		.payfit-sync__effects ul li { display: flex; align-items: center; justify-content: flex-start; gap: 8px; color: var(--ink-gray-7); }
		.payfit-sync__effects li span { flex: 1; text-align: start; }
		.payfit-sync__effects li svg { flex: none; margin: 0; }
		.payfit-picker__header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
		.payfit-picker__year { margin: 0; font-size: var(--text-xl); font-weight: 600; }
		.payfit-picker__grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
		.payfit-month { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 10px 12px;
			border: 1px solid var(--border-color); border-radius: var(--border-radius-md, 8px);
			background: var(--fg-color); color: var(--text-color); text-align: left; }
		.payfit-month:hover:not([disabled]) { background: var(--subtle-fg, var(--control-bg)); }
		.payfit-month:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
		.payfit-month--selected { border-color: var(--primary); box-shadow: inset 0 0 0 1px var(--primary); }
		.payfit-month[disabled] { opacity: 0.5; cursor: not-allowed; }
		.payfit-month__name { font-weight: 600; text-transform: capitalize; }
		.payfit-month__empty { color: var(--text-muted); font-size: var(--text-xs); }
		.payfit-picker__summary { margin: 12px 0 0; min-height: 2.5em; }
		@media (prefers-reduced-motion: no-preference) { .payfit-month { transition: background-color 0.15s; } }
		`,
		"payfit-connection-styles",
	);
}
