<script setup>
// The HR report catalogue, grouped by theme. Each entry opens the desk report
// viewer, which already provides filters, grouping, charts and export — porting
// all of that into /dokosrh would duplicate it without adding anything.
//
// Only reports the caller may actually run are listed: the list is filtered
// server-side against the Report doctype's own role permissions, so it never
// advertises something that then refuses to open.
import { computed } from "vue";
import { createResource } from "frappe-ui";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";

const reports = createResource({ url: "hrms.api.analytics.get_hr_reports", auto: true });

const groups = computed(() => reports.data?.groups || []);

function openReport(report) {
	window.open(`/app/query-report/${encodeURIComponent(report.name)}`, "_blank", "noopener");
}
</script>

<template>
	<div class="space-y-4">
		<AppEmptyState
			v-if="!reports.loading && !groups.length"
			icon="lucide-file-bar-chart"
			:title="__('No reports available')"
			:description="__('Your roles do not give access to any HR report.')"
		/>

		<SectionCard v-for="group in groups" :key="group.label" :title="group.label">
			<ul class="divide-y divide-outline-gray-1">
				<li v-for="report in group.reports" :key="report.name">
					<button
						type="button"
						class="flex w-full items-center justify-between gap-3 rounded px-1 py-2 text-left hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						:aria-label="`${__('Open report')} ${report.label}`"
						@click="openReport(report)"
					>
						<span class="min-w-0">
							<span class="block truncate text-sm text-ink-gray-8">
								{{ report.label }}
							</span>
							<span v-if="report.description" class="block text-xs text-ink-gray-5">
								{{ report.description }}
							</span>
						</span>
						<span class="shrink-0 text-xs text-ink-gray-4">{{ __("Open") }}</span>
					</button>
				</li>
			</ul>
		</SectionCard>
	</div>
</template>
