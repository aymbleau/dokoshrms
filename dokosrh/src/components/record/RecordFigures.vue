<script setup>
// The key-figure row at the top of a record page. Values come from two places:
// `from: "field"` reads the loaded document, `from: "server"` reads
// get_record_figures (which only computes things a single document cannot show).
// Tinted with the area hue so a record page reads as part of its area.
import { computed } from "vue";
import { formatAmount, formatDate, formatNumber } from "@/utils/format";

const props = defineProps({
	figures: { type: Array, default: () => [] },
	values: { type: Object, default: () => ({}) }, // fieldname -> value, from the document
	serverFigures: { type: Object, default: () => ({}) },
	currency: { type: String, default: "" },
	loading: { type: Boolean, default: false },
});

function display(figure) {
	const raw =
		figure.from === "server" ? props.serverFigures[figure.key] : props.values[figure.key];
	if (raw === null || raw === undefined || raw === "") return "—";
	switch (figure.type) {
		case "currency":
			return formatAmount(raw, props.currency);
		case "number":
			return formatNumber(raw, 1);
		case "date":
			return formatDate(raw);
		case "check":
			return raw ? __("Yes") : __("No");
		default:
			return String(raw);
	}
}

const items = computed(() =>
	props.figures.map((figure) => ({ ...figure, display: display(figure) })),
);
</script>

<template>
	<div v-if="items.length" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
		<div
			v-for="item in items"
			:key="item.key"
			class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
		>
			<p
				class="text-xs font-medium uppercase tracking-wide text-[var(--area-ink,theme(colors.ink.gray.5))]"
			>
				{{ item.label }}
			</p>
			<p class="mt-1 truncate text-xl font-semibold tabular-nums text-ink-gray-9">
				{{ loading ? "—" : item.display }}
			</p>
		</div>
	</div>
</template>
