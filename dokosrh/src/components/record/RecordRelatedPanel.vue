<script setup>
// One "related records" panel on a record page — the context a document cannot
// show about itself (a leave request's ledger, who else is away that week, the
// other claims by the same employee).
//
// These go through createListResource, i.e. frappe.client.get_list, ON PURPOSE:
// it runs the full permission stack, so get_permission_query_conditions and
// has_permission hooks always apply. Employee Document's confidential rows are
// filtered out by construction rather than by us remembering to.
import { computed, watch } from "vue";
import { createListResource } from "frappe-ui";
import { useRouter } from "vue-router";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute, hasDetailPage } from "@/utils/recordRoute";
import { formatAmount, formatDate, formatNumber } from "@/utils/format";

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

const list = createListResource({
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
		list.filters = buildFilters();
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
		case "datetime":
			return formatDate(raw);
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
	<section class="rounded-lg border border-outline-gray-2 bg-surface-white">
		<div
			class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3"
		>
			<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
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
			<table class="w-full text-sm">
				<thead>
					<tr
						class="border-b border-outline-gray-2 bg-surface-gray-2 text-left text-xs uppercase tracking-wide text-ink-gray-5"
					>
						<th
							v-for="col in columns"
							:key="col.key"
							scope="col"
							class="whitespace-nowrap px-4 py-2 font-medium"
						>
							{{ col.label }}
						</th>
					</tr>
				</thead>
				<tbody>
					<tr
						v-for="row in rows"
						:key="row.name"
						:role="canOpen ? 'button' : undefined"
						:tabindex="canOpen ? 0 : undefined"
						:aria-label="canOpen ? `${__('Open')} ${row.name}` : undefined"
						class="border-b border-outline-gray-1 last:border-0"
						:class="
							canOpen
								? 'cursor-pointer hover:bg-surface-gray-2 focus:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3'
								: ''
						"
						@click="openRow(row)"
						@keydown.enter.prevent="openRow(row)"
						@keydown.space.prevent="openRow(row)"
					>
						<td
							v-for="col in columns"
							:key="col.key"
							class="px-4 py-2 text-ink-gray-8"
						>
							<StatusBadge
								v-if="panel.statusField && col.key === panel.statusField"
								:status="row[col.key]"
							/>
							<span v-else>{{ cellValue(row, col) }}</span>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</section>
</template>
