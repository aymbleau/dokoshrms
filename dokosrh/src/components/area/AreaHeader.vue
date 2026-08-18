<script setup>
import { FeatherIcon } from "frappe-ui";
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";

defineProps({
	area: {
		type: Object,
		required: true,
	},

	summaryItems: {
		type: Array,
		default: () => [],
	},

	loading: {
		type: Boolean,
		default: false,
	},
});
</script>

<template>
	<div
		class="relative overflow-hidden rounded-2xl border border-outline-gray-2 bg-surface-white"
	>
		<!-- Decorative shapes -->
		<div class="absolute -right-20 -top-24 h-64 w-64 rounded-full bg-blue-50"></div>

		<div class="absolute -bottom-28 right-24 h-48 w-48 rounded-full bg-purple-50"></div>

		<div class="relative px-5 py-6 sm:px-7 sm:py-7">
			<!-- ICON / EYEBROW / DESCRIPTION -->
			<div class="max-w-2xl">
				<div class="mb-3 flex items-center gap-3">
					<div
						class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600"
					>
						<FeatherIcon :name="area.header?.icon || 'layers'" class="h-5 w-5" />
					</div>

					<span class="text-xs font-semibold uppercase tracking-wider text-blue-600">
						{{ area.header?.eyebrow || area.label }}
					</span>
				</div>

				<p
					v-if="area.header?.description"
					class="max-w-xl text-sm leading-6 text-gray-500 sm:text-base"
				>
					{{ area.header.description }}
				</p>
			</div>

			<!-- KPI -->
			<div v-if="summaryItems.length" class="mt-6 border-t border-outline-gray-2 pt-6">
				<AreaSummaryRow :items="summaryItems" :loading="loading" />
			</div>
		</div>
	</div>
</template>
