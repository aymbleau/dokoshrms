<script setup>
// Business HR timeline for the Employee profile. Merges the dated rows the
// employee-file tabs already return (leave requests, training needs, trainings,
// talent reviews, contract & tenure events) into one reverse-chronological
// feed, grouped by day. Every entry links to its record page.
//
// Comments and Frappe Versions are deliberately NOT part of this feed: they are
// document-level noise, RecordComments owns the discussion thread, and the
// generic RecordActivitySidebar is disabled for Employee in RecordPage.vue.
import { computed } from "vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { recordRoute } from "@/utils/recordRoute";
import { formatDate } from "@/utils/format";
import dayjs from "@/utils/dayjs";

const props = defineProps({
	// Employee-file tab payloads (reactive), passed down by EmployeeDetail so
	// the sidebar never refetches what the page already loaded.
	leave: { type: Object, default: null },
	skills: { type: Object, default: null },
	training: { type: Object, default: null },
	talent: { type: Object, default: null },
	contract: { type: Object, default: null },
	// Training Event name -> row, resolved once by the parent for both the
	// trainings section and this timeline.
	eventMap: { type: Object, default: () => ({}) },
	loading: { type: Boolean, default: false },
});

// Recent means recent: a profile needs the last few events, not the archive.
const MAX_ITEMS = 15;

function panelRows(payload, doctype) {
	const panel = (payload?.panels || []).find((p) => p.doctype === doctype);
	return panel?.rows || [];
}

const items = computed(() => {
	const out = [];

	for (const row of panelRows(props.leave, "Leave Application")) {
		out.push({
			key: `la-${row.name}`,
			doctype: "Leave Application",
			name: row.name,
			date: row.from_date,
			title: __(row.leave_type) || __("Leave request"),
			meta: row.total_leave_days ? __("{0} days", [row.total_leave_days]) : "",
			status: row.status || "",
		});
	}

	for (const row of panelRows(props.training, "Training Request")) {
		out.push({
			key: `tr-${row.name}`,
			doctype: "Training Request",
			name: row.name,
			date: row.request_date,
			title: row.training_program || row.linked_skill || __("Training request"),
			meta: "",
			status: row.status || "",
		});
	}

	for (const row of props.skills?.trainings || []) {
		if (!row.training) continue;
		const event = props.eventMap[row.training] || {};
		out.push({
			key: `te-${row.training}`,
			doctype: "Training Event",
			name: row.training,
			date: row.training_date,
			title: event.event_name || row.training,
			meta: "",
			status: event.event_status || "",
		});
	}

	for (const row of panelRows(props.talent, "Talent Review")) {
		out.push({
			key: `tal-${row.name}`,
			doctype: "Talent Review",
			name: row.name,
			date: row.review_date,
			title: row.review_cycle || __("Talent review"),
			meta: row.nine_box_cell || "",
			status: "",
		});
	}

	for (const row of panelRows(props.contract, "Employment Contract")) {
		out.push({
			key: `ec-${row.name}`,
			doctype: "Employment Contract",
			name: row.name,
			date: row.date_of_joining,
			title: row.contract_type || __("Contract"),
			meta: "",
			status: "",
		});
	}

	for (const row of panelRows(props.contract, "Employee Onboarding")) {
		out.push({
			key: `ob-${row.name}`,
			doctype: "Employee Onboarding",
			name: row.name,
			date: row.date_of_joining,
			title: __("Onboarding"),
			meta: "",
			status: row.boarding_status || "",
		});
	}

	for (const row of panelRows(props.contract, "Employee Promotion")) {
		out.push({
			key: `pr-${row.name}`,
			doctype: "Employee Promotion",
			name: row.name,
			date: row.promotion_date,
			title: __("Promotion"),
			meta: "",
			status: "",
		});
	}

	for (const row of panelRows(props.contract, "Employee Transfer")) {
		out.push({
			key: `tf-${row.name}`,
			doctype: "Employee Transfer",
			name: row.name,
			date: row.transfer_date,
			title: __("Transfer"),
			meta: row.new_company || row.department || "",
			status: "",
		});
	}

	for (const row of panelRows(props.contract, "Employee Separation")) {
		out.push({
			key: `sp-${row.name}`,
			doctype: "Employee Separation",
			name: row.name,
			date: row.resignation_letter_date,
			title: __("Separation"),
			meta: "",
			status: row.boarding_status || "",
		});
	}

	for (const row of panelRows(props.contract, "Exit Interview")) {
		out.push({
			key: `ei-${row.name}`,
			doctype: "Exit Interview",
			name: row.name,
			date: row.date,
			title: __("Exit interview"),
			meta: "",
			status: row.status || "",
		});
	}

	return out
		.filter((item) => item.date)
		.sort((a, b) => new Date(b.date) - new Date(a.date))
		.slice(0, MAX_ITEMS);
});

// Consecutive items sharing a day collapse under one heading:
// Today / Yesterday / a plain date.
const groups = computed(() => {
	const out = [];
	let current = null;
	for (const item of items.value) {
		const label = dayLabel(item.date);
		if (!current || current.label !== label) {
			current = { label, items: [] };
			out.push(current);
		}
		current.items.push(item);
	}
	return out;
});

function dayLabel(date) {
	const d = dayjs(date);
	if (d.isSame(dayjs(), "day")) return __("Today");
	if (d.isSame(dayjs().subtract(1, "day"), "day")) return __("Yesterday");
	return formatDate(date);
}
</script>

<template>
	<div>
		<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
			{{ __("Activity") }}
		</h4>

		<p v-if="loading && !groups.length" class="text-xs text-ink-gray-5">
			{{ __("Loading…") }}
		</p>
		<p v-else-if="!groups.length" class="text-xs text-ink-gray-4">
			{{ __("No activity yet") }}
		</p>

		<div v-else>
			<div v-for="group in groups" :key="group.label" class="mt-4 first:mt-0">
				<p class="mb-1.5 text-[10px] font-medium uppercase tracking-wide text-ink-gray-4">
					{{ group.label }}
				</p>
				<ul class="space-y-1">
					<li v-for="item in group.items" :key="item.key">
						<router-link
							:to="recordRoute(item.doctype, item.name)"
							class="-mx-2 block rounded-lg p-2 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						>
							<div class="flex items-start justify-between gap-2">
								<div class="min-w-0">
									<p class="truncate text-sm font-medium text-ink-gray-8">
										{{ item.title }}
									</p>
									<p v-if="item.meta" class="truncate text-xs text-ink-gray-5">
										{{ item.meta }}
									</p>
								</div>
								<StatusBadge
									v-if="item.status"
									:status="item.status"
									:doctype="item.doctype"
									class="shrink-0"
								/>
							</div>
						</router-link>
					</li>
				</ul>
			</div>
		</div>
	</div>
</template>
