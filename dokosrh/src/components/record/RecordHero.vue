<script setup>
// The identity band at the top of a record page: what this document is, who it
// concerns, and where it stands.
import { computed } from "vue";
import { BBadge } from "dokos-ui";
import StatusBadge from "@/components/StatusBadge.vue";
import { formatDate } from "@/utils/format";

const props = defineProps({
	record: { type: Object, required: true },
	view: { type: Object, default: () => ({}) },
	// fieldname -> value across every section, so the hero can read any field.
	values: { type: Object, default: () => ({}) },
	// The resolved display title, already shown as the page's <h1> in BHeader.
	title: { type: String, default: "" },
});

// Drop any subtitle part that just repeats the title: most doctypes' title_field
// is employee_name, which is also the natural first subtitle field, and echoing it
// immediately underneath reads like a rendering mistake.
const subtitle = computed(() =>
	(props.view.hero?.subtitle || [])
		.map((fieldname) => props.values[fieldname])
		.filter((value) => value && String(value) !== String(props.title))
		.join(" · "),
);

const status = computed(() => {
	const fieldname = props.view.hero?.status;
	return fieldname ? props.values[fieldname] : null;
});
const approvalStatus = computed(() => {
	if (props.record.doctype !== "Expense Claim") return null;
	return props.values.approval_status || null;
});

// Draft / Cancelled are docstatus, not a status field — surface them separately
// so a submitted document never looks editable.
const docstatusLabel = computed(() => {
	if (!props.record.is_submittable) return null;
	if (props.record.docstatus === 1) return __("Submitted");
	if (props.record.docstatus === 2) return __("Cancelled");
	return __("Draft");
});
const docstatusTheme = computed(
	() => ({ 0: "orange", 1: "green", 2: "red" })[props.record.docstatus] || "gray",
);
</script>

<template>
	<div
		class="rounded-5 border border-outline-gray-1 bg-surface-white p-4 sm:p-5"
	>
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div class="min-w-0">
				<p
					class="text-sm font-medium text-ink-gray-6"
				>
					{{ __(record.doctype) }}
				</p>
				<p v-if="subtitle" class="mt-0.5 truncate text-sm text-ink-gray-6">
					{{ subtitle }}
				</p>
			</div>

			<div class="flex flex-wrap items-center gap-2">
				<template v-if="record.doctype === 'Expense Claim'">
					<span v-if="status" class="inline-flex items-center gap-1.5">
						<span class="text-xs text-ink-gray-5">{{ __('Status:') }}</span>
						<StatusBadge :status="String(status)" :doctype="record.doctype" />
					</span>
					<span v-if="approvalStatus" class="inline-flex items-center gap-1.5">
						<span class="text-xs text-ink-gray-5">{{ __('Approval:') }}</span>
						<StatusBadge :status="String(approvalStatus)" :doctype="record.doctype" />
					</span>
					<span v-if="docstatusLabel" class="inline-flex items-center gap-1.5">
						<span class="text-xs text-ink-gray-5">{{ __('Document status:') }}</span>
						<BBadge :theme="docstatusTheme" variant="subtle">{{ docstatusLabel }}</BBadge>
					</span>
				</template>
				<template v-else>
					<StatusBadge v-if="status" :status="String(status)" :doctype="record.doctype" />
					<BBadge v-if="docstatusLabel" :theme="docstatusTheme" variant="subtle">
						{{ docstatusLabel }}
					</BBadge>
				</template>
			</div>
		</div>

		<dl class="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-gray-5">
			<div class="flex gap-1">
				<dt>{{ __("ID") }}</dt>
				<dd class="font-medium text-ink-gray-7">{{ record.name }}</dd>
			</div>
			<div class="flex gap-1">
				<dt>{{ __("Created") }}</dt>
				<dd class="font-medium text-ink-gray-7">{{ formatDate(record.creation) }}</dd>
			</div>
			<div v-if="!view.hero?.hideModified" class="flex gap-1">
				<dt>{{ __("Last modified") }}</dt>
				<dd class="font-medium text-ink-gray-7">{{ formatDate(record.modified) }}</dd>
			</div>
		</dl>
	</div>
</template>
