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
			<h3 class="mb-2 text-base font-medium text-ink-gray-9">
				{{ __("Leave balance") }}
			</h3>
			<AppEmptyState
				v-if="!balances.length"
				icon="lucide-calendar"
				:title="__('No leave balance')"
				:description="__('No leave allocations for this employee.')"
			/>
			<ul v-else class="divide-y divide-outline-gray-1">
				<li
					v-for="[type, balance] in balances"
					:key="type"
					class="flex items-center justify-between gap-4 py-3"
				>
					<span class="truncate text-sm font-medium text-ink-gray-8" :title="type">
						{{ __(type) }}
					</span>
					<span class="shrink-0 text-sm text-ink-gray-6">
						{{ formatNumber(balance.balance_leaves, 1) }}
						{{ __("of {0} allocated", [formatNumber(balance.allocated_leaves, 1)]) }}
					</span>
				</li>
			</ul>
		</section>

		<EmployeePanels :panels="panels" />
	</div>
</template>
