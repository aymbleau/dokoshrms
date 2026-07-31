<script setup>
// The default rendering of an Employee file tab: one table per panel, with
// columns described by the server (labels come from the doctype's own meta, so
// they stay translated and match what the rest of HRMS calls each field).
//
// Rows navigate to the record page when that doctype has one; otherwise they are
// inert text — better than a click that goes nowhere.
import AppEmptyState from "@/components/AppEmptyState.vue";
import RecordFieldView from "@/components/record/RecordFieldView.vue";
import { hasRecordPage, recordRoute } from "@/utils/recordRoute";
import { useRouter } from "vue-router";

const props = defineProps({
	panels: { type: Array, default: () => [] },
	// Panels with no rows are hidden by default; the tab stays readable when a
	// person simply has no promotions or no exit interview.
	showEmpty: { type: Boolean, default: false },
});

const router = useRouter();

const visible = () => props.panels.filter((p) => props.showEmpty || p.rows?.length);

function openRow(panel, row) {
	if (hasRecordPage(panel.doctype)) router.push(recordRoute(panel.doctype, row.name));
}
</script>

<template>
	<div class="space-y-4">
		<AppEmptyState
			v-if="!visible().length"
			icon="lucide-inbox"
			:title="__('Nothing recorded')"
			:description="__('There is no data for this employee in this section yet.')"
		/>

		<section
			v-for="panel in visible()"
			:key="panel.key"
			class="overflow-hidden rounded-lg border border-gray-200 bg-white"
		>
			<div
				class="flex items-center justify-between gap-3 border-b border-gray-100 px-4 py-3"
			>
				<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ panel.label }}
				</h3>
				<span class="text-xs tabular-nums text-gray-500">{{ panel.rows.length }}</span>
			</div>

			<AppEmptyState
				v-if="!panel.rows.length"
				icon="lucide-inbox"
				:title="__('Nothing recorded')"
			/>

			<div v-else class="overflow-x-auto">
				<table class="w-full text-sm">
					<thead>
						<tr
							class="border-b border-gray-200 bg-gray-50 text-left text-xs uppercase tracking-wide text-gray-500"
						>
							<th
								v-for="col in panel.columns"
								:key="col.fieldname"
								scope="col"
								class="whitespace-nowrap px-4 py-2 font-medium"
							>
								{{ col.label }}
							</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="row in panel.rows"
							:key="row.name"
							:role="hasRecordPage(panel.doctype) ? 'button' : undefined"
							:tabindex="hasRecordPage(panel.doctype) ? 0 : undefined"
							:aria-label="
								hasRecordPage(panel.doctype)
									? `${__('Open')} ${row.name}`
									: undefined
							"
							class="border-b border-gray-100 last:border-0"
							:class="
								hasRecordPage(panel.doctype)
									? 'cursor-pointer hover:bg-gray-50 focus:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3'
									: ''
							"
							@click="openRow(panel, row)"
							@keydown.enter.prevent="openRow(panel, row)"
							@keydown.space.prevent="openRow(panel, row)"
						>
							<td
								v-for="col in panel.columns"
								:key="col.fieldname"
								class="px-4 py-2 text-gray-800"
							>
								<RecordFieldView
									:field="{ ...col, value: row[col.fieldname] }"
									:record="row"
									:as-status="col.fieldname === 'status'"
								/>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</section>
	</div>
</template>
