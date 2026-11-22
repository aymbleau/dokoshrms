<script setup>
// One "related records" panel on a record page — the context a document cannot
// show about itself (a leave request's ledger, who else is away that week, the
// other claims by the same employee).
//
// These go through createListResource, i.e. frappe.client.get_list, ON PURPOSE:
// it runs the full permission stack, so get_permission_query_conditions and
// has_permission hooks always apply. Employee Vault Document's confidential rows are
// filtered out by construction rather than by us remembering to.
import { computed, watch } from "vue";
import { createListResource, createResource } from "frappe-ui";
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from "frappe-ui/list";
import { useRouter } from "vue-router";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute, hasDetailPage } from "@/utils/recordRoute";
import {
	formatAmount,
	formatDate,
	formatDateTime,
	formatNumber,
	formatUserDateTime,
} from "@/utils/format";
import { listColumnAlignmentClass } from "@/utils/listAlignment";

const props = defineProps({
	panel: { type: Object, required: true },
	// The loaded document as a flat fieldname -> value map, for filters(record).
	record: { type: Object, required: true },
});

const router = useRouter();

// `link` is the shorthand for "the fieldname on the related doctype pointing back
// here"; `filters` is the escape hatch when the relationship is not a back-link.
function buildFilters() {
	if (props.panel.filters) return props.panel.filters(props.record);
	if (props.panel.link) return { [props.panel.link]: props.record.name };
	return {};
}

const list = props.panel.method
	? createResource({
			url: props.panel.method,
			makeParams: () => ({ assignment: props.record.name }),
			auto: true,
		})
	: createListResource({
			doctype: props.panel.doctype,
			fields: [...new Set([...(props.panel.fields || ["name"]), "name"])],
			filters: buildFilters(),
			orderBy: props.panel.orderBy || "modified desc",
			pageLength: props.panel.limit || 10,
			auto: true,
		});

watch(
	() => props.record.name,
	() => {
		if (!props.panel.method) list.filters = buildFilters();
		list.reload();
	},
);

const rows = computed(() => list.data || []);
const columns = computed(() => props.panel.columns || [{ key: "name", label: __("Name") }]);
const canOpen = computed(() => hasDetailPage(props.panel.doctype));

function cellValue(row, col) {
	const raw = row[col.key];
	if (raw === null || raw === undefined || raw === "") return "—";
	switch (col.type) {
		case "date":
			return formatDate(raw);
		case "datetime":
			return formatDateTime(raw);
		case "user-datetime":
			return formatUserDateTime(raw);
		case "currency":
			return formatAmount(raw, row.currency);
		case "number":
			return formatNumber(raw, 1);
		default:
			return raw;
	}
}

function openRow(row) {
	if (canOpen.value) router.push(detailRoute(props.panel.doctype, row.name));
}
</script>

<template>
	<section class="rounded-5 border border-outline-gray-1 bg-surface-white">
		<div
			class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3"
		>
			<h3 class="text-base font-medium text-ink-gray-9">
				{{ panel.label }}
			</h3>
			<span v-if="rows.length" class="text-xs tabular-nums text-ink-gray-5">{{
				rows.length
			}}</span>
		</div>

		<div
			v-if="list.loading && !rows.length"
			class="px-4 py-6 text-center text-sm text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!rows.length"
			icon="lucide-inbox"
			:title="__('Nothing linked')"
			:description="__('No related records to show here.')"
		/>

		<div v-else class="overflow-x-auto">
			<List class="min-w-max w-full list-row-px-3 text-sm" :columns="columns.map(() => 'minmax(0, 1fr)')" :row-height="56">
				<ListHeader>
					<ListHeaderCell v-for="col in columns" :key="col.key" :class="listColumnAlignmentClass(col)">{{ col.label }}</ListHeaderCell>
				</ListHeader>
				<ListRows :items="rows" v-slot="{ item: row, value }">
					<ListRow
						:value="value"
						:aria-label="canOpen ? `${__('Open')} ${row.name}` : undefined"
						:on-click="canOpen ? () => openRow(row) : undefined"
					>
						<ListCell v-for="col in columns" :key="col.key" class="text-ink-gray-8" :class="listColumnAlignmentClass(col)">
							<StatusBadge
								v-if="panel.statusField && col.key === panel.statusField"
								:status="row[col.key]"
							/>
							<span v-else>{{ cellValue(row, col) }}</span>
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</div>
	</section>
</template>
