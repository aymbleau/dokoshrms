<script setup>
// A child table on a record page, read-only.
//
// Editing child rows stays in ResourceFormDialog (which already has the inline
// add/remove grid): a page edits one SECTION at a time, and a grid is not a
// section — mixing the two would mean two different save paths on one screen.
import { computed } from "vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import RecordFieldView from "@/components/record/RecordFieldView.vue";
import { listColumnAlignmentClass } from "@/utils/listAlignment";

const props = defineProps({
	table: { type: Object, required: true },
	record: { type: Object, default: () => ({}) },
});

// Grids get unreadable past a handful of columns; keep the ones a reader scans.
const MAX_COLUMNS = 6;
const columns = computed(() => {
	const limit = props.table.child_doctype === "Timesheet Detail" ? 7 : MAX_COLUMNS;
	return (props.table.columns || []).slice(0, limit);
});
const rows = computed(() => props.table.rows || []);
</script>

<template>
	<section class="rounded-5 border border-outline-gray-1 bg-surface-white">
		<div class="border-b border-outline-gray-1 px-4 py-3">
			<h3 class="text-base font-medium text-ink-gray-9">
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
						class="border-b border-outline-gray-1 bg-surface-gray-1 text-left text-sm text-ink-gray-6"
					>
						<th
							v-for="col in columns"
							:key="col.fieldname"
							scope="col"
							class="whitespace-nowrap px-4 py-3 font-medium"
							:class="listColumnAlignmentClass(col)"
						>
							{{ col.label }}
						</th>
					</tr>
				</thead>
				<tbody>
					<tr
						v-for="(row, index) in rows"
						:key="index"
						class="border-b border-outline-gray-1 last:border-0"
					>
						<td
							v-for="col in columns"
							:key="col.fieldname"
							class="px-4 py-3 text-ink-gray-8"
							:class="listColumnAlignmentClass(col)"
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
