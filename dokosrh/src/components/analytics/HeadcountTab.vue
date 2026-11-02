<script setup>
// Headcount analytics: movements over time, and the current workforce broken down
// three ways. Every bar is clickable — it routes to the People list filtered to
// exactly what was counted, using the filter the server returned alongside the
// bucket rather than one rebuilt here (which could disagree with the count).
//
// Charts come from frappe-ui's echarts wrappers; no extra dependency is involved.
import { computed, ref, watch } from "vue";
import { createResource, AxisChart, DonutChart } from "frappe-ui";
import { useRouter } from "vue-router";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";

const router = useRouter();
const company = ref(null);

const analytics = createResource({
	url: "hrms.api.analytics.get_hr_analytics",
	makeParams: () => ({ company: company.value }),
	auto: true,
});

watch(company, () => analytics.reload());

const movements = computed(() => analytics.data?.movements || []);
const hasData = computed(() => movements.value.some((row) => row.closing > 0));

// The report's own summary row, reused verbatim so the cards and the report agree.
const summaryItems = computed(() =>
	(analytics.data?.summary || []).map((entry) => ({
		key: entry.label,
		label: entry.label,
		value: entry.value,
	})),
);

const movementConfig = computed(() => ({
	data: movements.value,
	title: __("Joiners and leavers"),
	xAxis: { key: "month", type: "category" },
	yAxis: {},
	series: [
		{ name: "joiners", type: "bar" },
		{ name: "leavers", type: "bar" },
	],
}));

const headcountConfig = computed(() => ({
	data: movements.value,
	title: __("Headcount"),
	xAxis: { key: "month", type: "category" },
	yAxis: {},
	series: [{ name: "closing", type: "line", showDataPoints: true }],
}));

function donutConfig(buckets, title) {
	return {
		data: buckets.map((bucket) => ({ label: bucket.label, value: bucket.value })),
		title,
		categoryColumn: "label",
		valueColumn: "value",
	};
}

const byDepartment = computed(() => analytics.data?.by_department || []);
const byEmploymentType = computed(() => analytics.data?.by_employment_type || []);
const byGender = computed(() => analytics.data?.by_gender || []);

// Drill-down: hand the server's own filter to the People list.
function drillDown(bucket) {
	if (!bucket.filters) return;
	router.push({
		name: "People",
		params: { tab: "employees" },
		query: { filters: JSON.stringify(bucket.filters) },
	});
}
</script>

<template>
	<div class="min-w-0 space-y-4">
		<div class="flex flex-wrap items-center gap-2">
			<BFrappeLink
				v-model="company"
				doctype="Company"
				:placeholder="__('All companies')"
				class="w-full max-w-full sm:w-64"
			/>
		</div>

		<AppEmptyState
			v-if="!analytics.loading && !hasData"
			icon="lucide-bar-chart-3"
			:title="__('Not enough data yet')"
			:description="
				__('Headcount analytics appear once employees have joining dates on record.')
			"
		/>

		<template v-else>
			<AreaSummaryRow :items="summaryItems" :loading="!!analytics.loading" />

			<SectionCard :title="__('Movements')">
				<div class="headcount-chart h-72 min-w-0 w-full">
					<AxisChart :config="movementConfig" />
				</div>
			</SectionCard>

			<SectionCard :title="__('Headcount evolution')">
				<div class="headcount-chart h-72 min-w-0 w-full">
					<AxisChart :config="headcountConfig" />
				</div>
			</SectionCard>

			<div class="grid min-w-0 grid-cols-1 gap-4 lg:grid-cols-2">
				<SectionCard class="min-w-0" :title="__('By department')">
					<!-- The list doubles as the drill-down affordance: a donut slice is a
					     poor click target, so the buckets are also rendered as buttons. -->
					<div class="headcount-chart h-80 min-w-0 w-full">
						<DonutChart :config="donutConfig(byDepartment, __('By department'))" />
					</div>
					<ul class="mt-2 divide-y divide-outline-gray-1">
						<li v-for="bucket in byDepartment" :key="bucket.label">
							<button
								type="button"
								class="flex w-full items-center justify-between rounded px-1 py-1.5 text-left text-sm hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:disabled="!bucket.filters"
								:aria-label="`${__('Show employees in')} ${bucket.label}`"
								@click="drillDown(bucket)"
							>
								<span class="truncate text-ink-gray-8">{{ bucket.label }}</span>
								<span class="tabular-nums text-ink-gray-5">{{
									bucket.value
								}}</span>
							</button>
						</li>
					</ul>
				</SectionCard>

				<SectionCard class="min-w-0" :title="__('By contract type')">
					<div class="headcount-chart h-80 min-w-0 w-full">
						<DonutChart
							:config="donutConfig(byEmploymentType, __('By contract type'))"
						/>
					</div>
					<ul class="mt-2 divide-y divide-outline-gray-1">
						<li v-for="bucket in byEmploymentType" :key="bucket.label">
							<button
								type="button"
								class="flex w-full items-center justify-between rounded px-1 py-1.5 text-left text-sm hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:disabled="!bucket.filters"
								:aria-label="`${__('Show employees on')} ${bucket.label}`"
								@click="drillDown(bucket)"
							>
								<span class="truncate text-ink-gray-8">{{ bucket.label }}</span>
								<span class="tabular-nums text-ink-gray-5">{{
									bucket.value
								}}</span>
							</button>
						</li>
					</ul>
				</SectionCard>
			</div>

			<SectionCard :title="__('Gender split')">
				<p class="mb-2 text-xs text-ink-gray-5">
					{{
						__(
							"Distribution only. The regulatory Index Égalité Professionnelle calculation is not covered.",
						)
					}}
				</p>
				<div class="headcount-chart h-80 min-w-0 w-full">
					<DonutChart :config="donutConfig(byGender, __('Gender split'))" />
				</div>
			</SectionCard>
		</template>
	</div>
</template>


<style scoped>
.headcount-chart :deep([dir="ltr"]) {
  box-sizing: border-box;
  width: 100%;
  max-width: 100%;
  min-width: 0 !important;
  min-height: 0 !important;
}
</style>
