<script setup>
// The identity band at the top of a record page: what this document is, who it
// concerns, and where it stands. Tinted with the area hue.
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
		class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
	>
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div class="min-w-0">
				<p
					class="text-xs font-medium uppercase tracking-wide text-[var(--area-ink,theme(colors.ink.gray.5))]"
				>
					{{ __(record.doctype) }}
				</p>
				<p v-if="subtitle" class="mt-0.5 truncate text-sm text-ink-gray-6">
					{{ subtitle }}
				</p>
			</div>

			<div class="flex flex-wrap items-center gap-2">
				<StatusBadge v-if="status" :status="String(status)" :doctype="record.doctype" />
				<BBadge v-if="docstatusLabel" :theme="docstatusTheme" variant="subtle">
					{{ docstatusLabel }}
				</BBadge>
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
