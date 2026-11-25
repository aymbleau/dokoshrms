<script setup>
import { BAvatar } from "dokos-ui";
import { recordRoute } from "@/utils/recordRoute";

defineProps({
	companyEmail: { type: String, default: "" },
	personalEmail: { type: String, default: "" },
	cellNumber: { type: String, default: "" },
	manager: { type: Object, default: null },
	directReports: { type: Array, default: () => [] },
});
</script>

<template>
	<div class="space-y-5">
		<div v-if="companyEmail || personalEmail || cellNumber">
			<h4 class="mb-3 text-sm font-medium text-ink-gray-7">{{ __("Contact") }}</h4>
			<div class="space-y-3">
				<div v-if="companyEmail">
					<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Email") }}</p>
					<p class="truncate text-sm text-ink-gray-8">{{ companyEmail }}</p>
				</div>
				<div v-if="personalEmail">
					<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Personal email") }}</p>
					<p class="truncate text-sm text-ink-gray-8">{{ personalEmail }}</p>
				</div>
				<div v-if="cellNumber">
					<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Phone") }}</p>
					<p class="text-sm text-ink-gray-8">{{ cellNumber }}</p>
				</div>
			</div>
		</div>

		<section v-if="manager" aria-labelledby="employee-manager-title">
			<h4 id="employee-manager-title" class="mb-3 text-sm font-medium text-ink-gray-7">{{ __("Reports to") }}</h4>
			<RouterLink
				:to="recordRoute('Employee', manager.name)"
				class="flex items-center gap-2 rounded-lg bg-surface-white p-2 text-sm text-ink-gray-8 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			>
				<BAvatar :label="manager.employee_name" :image="manager.image" size="sm" />
				<span class="min-w-0">
					<span class="block truncate font-medium">{{ manager.employee_name }}</span>
					<span v-if="manager.designation" class="block truncate text-xs text-ink-gray-5">{{ manager.designation }}</span>
				</span>
			</RouterLink>
		</section>

		<section v-if="directReports.length" aria-labelledby="employee-direct-reports-title">
			<h4 id="employee-direct-reports-title" class="mb-3 text-sm font-medium text-ink-gray-7">{{ __("Direct reports") }} ({{ directReports.length }})</h4>
			<ul class="space-y-1">
				<li v-for="report in directReports" :key="report.name">
					<RouterLink
						:to="recordRoute('Employee', report.name)"
						class="flex items-center gap-2 rounded-lg p-2 text-sm text-ink-gray-8 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					>
						<BAvatar :label="report.employee_name" :image="report.image" size="sm" />
						<span class="truncate">{{ report.employee_name }}</span>
					</RouterLink>
				</li>
			</ul>
		</section>
	</div>
</template>
