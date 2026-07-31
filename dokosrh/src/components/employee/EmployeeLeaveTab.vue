<script setup>
// Leave tab: balances first (the number people actually came for), then the
// requests, allocations and policy history underneath.
import { computed } from "vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import EmployeePanels from "@/components/employee/EmployeePanels.vue";
import { formatNumber } from "@/utils/format";

const props = defineProps({
	payload: { type: Object, default: () => ({}) },
});

const balances = computed(() => Object.entries(props.payload.balances || {}));
const panels = computed(() => props.payload.panels || []);
</script>

<template>
	<div class="space-y-4">
		<section>
			<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
				{{ __("Leave balance") }}
			</h3>
			<AppEmptyState
				v-if="!balances.length"
				icon="lucide-calendar"
				:title="__('No leave balance')"
				:description="__('No leave allocations for this employee.')"
			/>
			<div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
				<div
					v-for="[type, balance] in balances"
					:key="type"
					class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
				>
					<p
						class="truncate text-xs font-medium text-[var(--area-ink,theme(colors.ink.gray.5))]"
						:title="type"
					>
						{{ __(type) }}
					</p>
					<p class="mt-1 text-2xl font-semibold tabular-nums text-ink-gray-9">
						{{ formatNumber(balance.balance_leaves, 1) }}
					</p>
					<p class="text-xs text-ink-gray-5">
						{{ __("of {0} allocated", [formatNumber(balance.allocated_leaves, 1)]) }}
					</p>
				</div>
			</div>
		</section>

		<EmployeePanels :panels="panels" />
	</div>
</template>
