frappe.ui.form.on("Feedback Campaign", {
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;

		if (frm.doc.status === "Draft") {
			frm.add_custom_button(
				__("Launch Campaign"),
				async () => {
					await frm.call("launch");
					await frm.reload_doc();
				},
				__("Actions"),
			);
		}

		if (frm.doc.launched_on) {
			frm.add_custom_button(
				__("View Results"),
				async () => {
					const response = await frm.call("get_results");
					show_campaign_results(response.message);
				},
				__("Actions"),
			);
		}

		if (frm.doc.status === "In Progress") {
			frm.add_custom_button(
				__("Cancel Campaign"),
				() =>
					frappe.confirm(__("Cancel this campaign and remove pending feedback drafts?"), async () => {
						await frm.call("cancel_campaign");
						await frm.reload_doc();
					}),
				__("Actions"),
			);
		}
	},
});

function show_campaign_results(data) {
	if (!data) return;
	const rows = (data.results || [])
		.map((result) => {
			const reviewers = data.is_anonymous
				? ""
				: (result.reviewers || []).map((reviewer) => frappe.utils.escape_html(reviewer.reviewer_name || reviewer.reviewer)).join(", ");
			return `<tr>
				<td>${frappe.utils.escape_html(result.relationship)}</td>
				<td class="text-right">${frappe.utils.escape_html(String(result.responses))}</td>
				<td class="text-right">${frappe.utils.escape_html(String(result.average_score))}</td>
				${data.is_anonymous ? "" : `<td>${reviewers}</td>`}
			</tr>`;
		})
		.join("");
	const reviewerHeader = data.is_anonymous ? "" : `<th>${__("Reviewers")}</th>`;
	const message = `<p>${__("Responses received")}: ${data.received} / ${data.expected}</p>
		<table class="table table-bordered">
			<thead><tr><th>${__("Relationship")}</th><th class="text-right">${__("Responses")}</th><th class="text-right">${__("Average score")}</th>${reviewerHeader}</tr></thead>
			<tbody>${rows || `<tr><td colspan="${data.is_anonymous ? 3 : 4}" class="text-muted">${__("No submitted feedback yet")}</td></tr>`}</tbody>
		</table>`;
	frappe.msgprint({ title: __("360° Campaign Results"), message, wide: true });
}
