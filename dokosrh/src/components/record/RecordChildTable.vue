<script setup>
// A child table on a record page, read-only.
//
// Editing child rows stays in ResourceFormDialog (which already has the inline
// add/remove grid): a page edits one SECTION at a time, and a grid is not a
// section — mixing the two would mean two different save paths on one screen.
import { computed } from "vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import RecordFieldView from "@/components/record/RecordFieldView.vue";

const props = defineProps({
	table: { type: Object, required: true },
	record: { type: Object, default: () => ({}) },
});

// Grids get unreadable past a handful of columns; keep the ones a reader scans.
const MAX_COLUMNS = 6;
const columns = computed(() => (props.table.columns || []).slice(0, MAX_COLUMNS));
const rows = computed(() => props.table.rows || []);
</script>

<template>
	<section class="rounded-lg border border-gray-200 bg-white">
		<div class="border-b border-gray-100 px-4 py-3">
			<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
				{{ table.label }}
			</h3>
		</div>

		<AppEmptyState
			v-if="!rows.length"
			icon="lucide-table"
			:title="__('No rows')"
			:description="__('This table is empty.')"
		/>

		<div v-else class="overflow-x-auto">
			<table class="w-full text-sm">
				<thead>
					<tr
						class="border-b border-gray-200 bg-gray-50 text-left text-xs uppercase tracking-wide text-gray-500"
					>
						<th
							v-for="col in columns"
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
						v-for="(row, index) in rows"
						:key="index"
						class="border-b border-gray-100 last:border-0"
					>
						<td
							v-for="col in columns"
							:key="col.fieldname"
							class="px-4 py-2 text-gray-800"
						>
							<RecordFieldView
								:field="{ ...col, value: row[col.fieldname] }"
								:record="record"
							/>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</section>
</template>
