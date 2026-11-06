<script setup>
// RH expense-claims list (expenses-admin/claims only).
//
// Same filter UX as self-service /expenses (Expense.vue): inline selects in a
// horizontal bar driving a server-side query — plus the generic ListFilter
// popover, untouched, for every other criterion. Both feed ONE filter set, so
// quick filters, generic rows, search, sort and Reset stay a single state.
//
// Wired through the tab config (`component:`), like the analytics/skill tabs:
// AreaPage, ResourceListTab and ListFilter are neither modified nor reused
// here — only shared data/utils (directory, listViewFields, listFilters,
// recordRoute, format) and the StatusBadge pill.
import { ref, computed, watch, onMounted } from "vue";
import { useRouter } from "vue-router";
import { createListResource } from "frappe-ui";
import { ArrowDown, ArrowUp } from "lucide-vue-next";
import StatusBadge from "@/components/StatusBadge.vue";
import ExpensePaymentButton from "@/components/expenses/ExpensePaymentButton.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ListFilter from "@/components/area/ListFilter.vue";
import { allEmployees } from "@/data/directory";
import { fetchListViewFields, isSchemaLoading, listViewFields } from "@/data/listViewFields";
import { activeFilterCount, toFrappeFilters, toSearchFilters } from "@/utils/listFilters";
import { detailRoute } from "@/utils/recordRoute";
import { formatDate, formatAmount, formatNumber } from "@/utils/format";

const props = defineProps({
	config: { type: Object, required: true },
});

const router = useRouter();

// Quick filters (Expense.vue pattern: one ref per select, "all" = no filter).
const search = ref("");
const statusFilter = ref("all");
const validationFilter = ref("all");
const employeeFilter = ref("all");
// Generic rows, edited in the ListFilter popover.
const filterRows = ref([]);
// null field = the tab's configured order; a column click overrides it.
const sort = ref({ field: null, direction: "desc" });

const statusOptions = [
	{ label: __("Tous"), value: "all" },
	{ label: __("Brouillon"), value: "Draft" },
	{ label: __("En attente de validation"), value: "Submitted" },
	{ label: __("Approuvée"), value: "Approved" },
	{ label: __("À payer"), value: "Unpaid" },
	{ label: __("Partiellement payée"), value: "Partially Paid" },
	{ label: __("Payée"), value: "Paid" },
	{ label: __("Rejetée"), value: "Rejected" },
	{ label: __("Annulée"), value: "Cancelled" },
];

const validationOptions = [
	{ label: __("Toutes"), value: "all" },
	{ label: __("Brouillon"), value: "Draft" },
	{ label: __("Approuvée"), value: "Approved" },
	{ label: __("Rejetée"), value: "Rejected" },
	{ label: __("Annulée"), value: "Cancelled" },
];

const employeeOptions = computed(() => [
	{ label: __("Tous"), value: "all" },
	...(allEmployees.data || []).map((employee) => ({
		label: employee.employee_name || employee.name,
		value: employee.name,
	})),
]);

const defaultOrderBy = computed(() => props.config.orderBy || "modified desc");
const orderBy = computed(() =>
	sort.value.field ? `${sort.value.field} ${sort.value.direction}` : defaultOrderBy.value,
);

// Quick selects constrain the same server query as the generic rows: status,
// validation and employee are plain Frappe filters ANDed underneath.
const quickFilters = computed(() => {
	const filters = [];
	if (statusFilter.value !== "all") filters.push(["status", "=", statusFilter.value]);
	if (validationFilter.value !== "all")
		filters.push(["approval_status", "=", validationFilter.value]);
	if (employeeFilter.value !== "all") filters.push(["employee", "=", employeeFilter.value]);
	return filters;
});

const queryFilters = computed(() => [
	...toFrappeFilters(props.config.filters, filterRows.value),
	...quickFilters.value,
]);
const filterCount = computed(() => activeFilterCount(filterRows.value));

const schema = computed(() => listViewFields(props.config.doctype));
const schemaLoading = computed(() => isSchemaLoading(props.config.doctype));

const searchFilters = computed(() =>
	toSearchFilters(search.value, schema.value?.search_fields || []),
);

const listFields = (config) => [...new Set([...(config.fields || ["name"]), "docstatus"])];

const list = createListResource({
	doctype: props.config.doctype,
	fields: listFields(props.config),
	filters: queryFilters.value,
	orFilters: searchFilters.value,
	orderBy: orderBy.value,
	pageLength: 100,
	auto: true,
});

const rows = computed(() => list.data || []);
const columns = computed(() => props.config.columns || [{ key: "name", label: __("Name") }]);

function runQuery() {
	list.doctype = props.config.doctype;
	list.fields = listFields(props.config);
	list.filters = queryFilters.value;
	list.orFilters = searchFilters.value;
	list.orderBy = orderBy.value;
	list.start = 0;
	list.reload();
}

watch([queryFilters, searchFilters, orderBy], runQuery);
watch(
	() => props.config.doctype,
	(doctype) => {
		resetView();
		fetchListViewFields(doctype);
		runQuery();
	},
);

onMounted(() => fetchListViewFields(props.config.doctype));

const isNarrowed = computed(
	() =>
		!!(
			filterCount.value ||
			search.value.trim() ||
			sort.value.field ||
			statusFilter.value !== "all" ||
			validationFilter.value !== "all" ||
			employeeFilter.value !== "all"
		),
);

function resetView() {
	search.value = "";
	statusFilter.value = "all";
	validationFilter.value = "all";
	employeeFilter.value = "all";
	filterRows.value = [];
	sort.value = { field: null, direction: "desc" };
}

function toggleSort(col) {
	sort.value =
		sort.value.field === col.key
			? { field: col.key, direction: sort.value.direction === "asc" ? "desc" : "asc" }
			: { field: col.key, direction: "asc" };
}

function ariaSort(col) {
	if (sort.value.field !== col.key) return "none";
	return sort.value.direction === "asc" ? "ascending" : "descending";
}

function openRow(row) {
	router.push(detailRoute(props.config.doctype, row.name));
}

function cellValue(row, col) {
	const raw = row[col.key];
	if (col.format) return col.format(raw, row);
	switch (col.type) {
		case "date":
		case "datetime":
			return raw ? formatDate(raw) : "";
		case "currency":
			return raw != null ? formatAmount(raw, row.currency) : "";
		case "number":
			return raw != null ? formatNumber(raw) : "";
		default:
			return raw ?? "";
	}
}
</script>

<template>
	<div class="space-y-3">
		<!-- Quick filters (Expense.vue pattern) + generic ListFilter: one query. -->
		<div class="flex items-end gap-2 flex-wrap">
			<div class="w-48">
				<label for="claims-search" class="sr-only">
					{{ __("Rechercher...") }}
				</label>
				<input
					id="claims-search"
					v-model="search"
					type="search"
					:placeholder="__('Rechercher...')"
					class="w-full text-sm text-ink-gray-9 placeholder:text-ink-gray-4 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
				/>
			</div>

			<div class="w-40">
				<label for="claims-status-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("État de la note") }}
				</label>
				<select
					id="claims-status-filter"
					v-model="statusFilter"
					class="w-full text-sm text-ink-gray-9 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
				>
					<option
						v-for="opt in statusOptions"
						:key="opt.value"
						:value="opt.value"
					>
						{{ opt.label }}
					</option>
				</select>
			</div>

			<div class="w-36">
				<label for="claims-validation-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("Décision de validation") }}
				</label>
				<select
					id="claims-validation-filter"
					v-model="validationFilter"
					class="w-full text-sm text-ink-gray-9 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
				>
					<option
						v-for="opt in validationOptions"
						:key="opt.value"
						:value="opt.value"
					>
						{{ opt.label }}
					</option>
				</select>
			</div>

			<div class="w-48">
				<label for="claims-employee-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("Collaborateur") }}
				</label>
				<select
					id="claims-employee-filter"
					v-model="employeeFilter"
					class="w-full text-sm text-ink-gray-9 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
				>
					<option
						v-for="opt in employeeOptions"
						:key="opt.value"
						:value="opt.value"
					>
						{{ opt.label }}
					</option>
				</select>
			</div>

			<ListFilter v-model="filterRows" :fields="schema?.fields || []" :loading="schemaLoading" />
			<Button v-if="isNarrowed" variant="ghost" @click="resetView">
				{{ __("Reset") }}
			</Button>
		</div>

		<p aria-live="polite" class="sr-only">
			{{ list.loading ? __("Loading…") : __("{0} records shown", [rows.length]) }}
		</p>

		<div v-if="list.loading && !rows.length" class="py-8 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState v-else-if="!rows.length && isNarrowed" icon="lucide-search-x" :title="__('No matching records')"
			:description="__('No record matches this search and filters.')">
			<Button variant="subtle" @click="resetView">{{
				__("Clear search and filters")
			}}</Button>
		</AppEmptyState>
		<AppEmptyState v-else-if="!rows.length" icon="lucide-inbox" :title="__('Nothing here yet')"
			:description="__('Create the first record to get started.')" />

		<div v-else class="overflow-hidden rounded-5 border border-outline-gray-1 bg-surface-white">
			<div class="overflow-x-auto">
			<table class="w-full text-sm">
				<thead>
					<tr
						class="border-b border-outline-gray-1 bg-surface-gray-1 text-left text-sm text-ink-gray-6">
						<th v-for="col in columns" :key="col.key" scope="col" :aria-sort="ariaSort(col)"
							class="whitespace-nowrap font-medium">
							<button type="button"
								class="flex w-full items-center gap-1 px-4 py-3 text-left hover:text-ink-gray-9 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								@click="toggleSort(col)">
								{{ col.label }}
								<ArrowUp v-if="sort.field === col.key && sort.direction === 'asc'" class="h-3 w-3"
									aria-hidden="true" />
								<ArrowDown v-else-if="sort.field === col.key" class="h-3 w-3" aria-hidden="true" />
							</button>
						</th>
						<th scope="col" class="whitespace-nowrap px-4 py-3 font-medium">{{ __("Actions") }}</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in rows" :key="row.name" role="button" tabindex="0"
						:aria-label="`${__('Open')} ${row[columns[0].key] || row.name}`"
						class="cursor-pointer border-b border-outline-gray-1 last:border-0 hover:bg-surface-gray-1 focus:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="openRow(row)" @keydown.enter.prevent="openRow(row)"
						@keydown.space.prevent="openRow(row)">
						<td v-for="col in columns" :key="col.key" class="whitespace-nowrap px-4 py-3 text-ink-gray-8">
							<StatusBadge v-if="config.statusField && col.key === config.statusField"
								:status="row[col.key]" :doctype="config.doctype" />
							<span v-else>{{ cellValue(row, col) }}</span>
						</td>
						<td class="px-4 py-3" @click.stop @keydown.stop>
							<ExpensePaymentButton :name="row.name" :status="row.status" :docstatus="row.docstatus"
								:approval-status="row.approval_status" @paid="runQuery" />
						</td>
					</tr>
				</tbody>
			</table>
			</div>
		</div>
	</div>
</template>
