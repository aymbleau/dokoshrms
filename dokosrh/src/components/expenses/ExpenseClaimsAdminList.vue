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
import { createListResource, FormControl, toast } from "frappe-ui";
import { Check, Eye, Search, X } from "lucide-vue-next";
import {
	List,
	ListCell,
	ListHeader,
	ListHeaderCell,
	ListHeaderCellSort,
	ListRow,
	ListRows,
} from "frappe-ui/list";
import StatusBadge from "@/components/StatusBadge.vue";
import ExpensePaymentButton from "@/components/expenses/ExpensePaymentButton.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ListFilter from "@/components/area/ListFilter.vue";
import { allEmployees } from "@/data/directory";
import { fetchListViewFields, isSchemaLoading, listViewFields } from "@/data/listViewFields";
import { activeFilterCount, toFrappeFilters, toSearchFilters } from "@/utils/listFilters";
import { detailRoute } from "@/utils/recordRoute";
import { formatDate, formatAmount, formatNumber } from "@/utils/format";
import { isEndAlignedColumn, listColumnAlignmentClass } from "@/utils/listAlignment";
import { session } from "@/data/session";
import { approveRequest, rejectRequest } from "@/data/requests";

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
const busy = ref(null);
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
	url: "hrms.api.dokosrh.get_expense_claims_admin",
	fields: listFields(props.config),
	filters: queryFilters.value,
	orFilters: searchFilters.value,
	orderBy: orderBy.value,
	pageLength: 100,
	auto: true,
});

const rows = computed(() => list.data || []);
const columns = computed(() => props.config.columns || [{ key: "name", label: __("Name") }]);
const canDecideClaims = computed(
	() => session.roles.includes("HR Manager"),
);

function runQuery() {
	list.doctype = props.config.doctype;
	list.fields = listFields(props.config);
	list.filters = queryFilters.value;
	list.orFilters = searchFilters.value;
	list.orderBy = orderBy.value;
	list.start = 0;
	return list.reload();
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

function openRow(row) {
	router.push(detailRoute(props.config.doctype, row.name));
}

function canDecide(row) {
	return (
		canDecideClaims.value &&
		row.docstatus === 0 &&
		!!row.expense_approver &&
		["Draft", "Approved"].includes(row.approval_status)
	);
}

async function decide(row, approve) {
	if (!canDecide(row)) return;
	busy.value = row.name;
	const action = approve ? approveRequest : rejectRequest;
	try {
		await action.submit({ doctype: "Expense Claim", name: row.name });
		toast.success(approve ? __("Approved") : __("Rejected"));
		await runQuery();
	} catch (e) {
		toast.error(action.error?.messages?.[0] || e?.message || __("Action failed"));
	} finally {
		busy.value = null;
	}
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
			<div role="search" class="w-48">
				<FormControl v-model="search" type="text" :placeholder="__('Rechercher...')" :aria-label="__('Rechercher...')">
					<template #prefix><Search class="h-4 w-4 text-ink-gray-5" /></template>
				</FormControl>
			</div>

			<div class="w-40">
				<label for="claims-status-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("État de la note") }}
				</label>
				<FormControl
					v-model="statusFilter"
					type="select"
					:label="__('État de la note')"
					:options="statusOptions"
				/>
			</div>

			<div class="w-36">
				<label for="claims-validation-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("Décision de validation") }}
				</label>
				<FormControl
					v-model="validationFilter"
					type="select"
					:label="__('Décision de validation')"
					:options="validationOptions"
				/>
			</div>

			<div class="w-48">
				<label for="claims-employee-filter" class="mb-1 block text-xs font-medium text-ink-gray-5">
					{{ __("Collaborateur") }}
				</label>
				<FormControl
					v-model="employeeFilter"
					type="select"
					:label="__('Collaborateur')"
					:options="employeeOptions"
				/>
			</div>

			<ListFilter v-model="filterRows" :fields="schema?.fields || []" :loading="schemaLoading" />
			<Button v-if="isNarrowed" variant="ghost" @click="resetView">
				{{ __("Reset") }}
			</Button>
		</div>

		<p aria-live="polite" class="sr-only">
			{{ list.list.loading ? __("Loading…") : __("{0} records shown", [rows.length]) }}
		</p>

		<div v-if="list.list.loading && !rows.length" class="py-8 text-center text-ink-gray-5">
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
				<List class="min-w-max w-full list-row-px-3 text-sm" :columns="[...columns.map(() => 'minmax(0, 1fr)'), '10rem']" :row-height="56">
					<ListHeader>
						<ListHeaderCellSort
							v-for="col in columns"
							:key="col.key"
							:align="isEndAlignedColumn(col) ? 'end' : 'start'"
							:direction="sort.field === col.key ? sort.direction : null"
							@click="toggleSort(col)"
						>{{ col.label }}</ListHeaderCellSort>
						<ListHeaderCell>{{ __("Actions") }}</ListHeaderCell>
					</ListHeader>
					<ListRows :items="rows" v-slot="{ item: row, value }">
						<ListRow :value="value" class="relative">
							<ListCell v-for="col in columns" :key="col.key" class="whitespace-nowrap text-ink-gray-8" :class="listColumnAlignmentClass(col)">
								<button
									v-if="col === columns[0]"
									type="button"
									class="absolute inset-0"
									:aria-label="`${__('Open')} ${row[col.key] || row.name}`"
									@click="openRow(row)"
								/>
								<StatusBadge v-if="config.statusField && col.key === config.statusField"
									:status="row[col.key]" :doctype="config.doctype" />
								<span v-else>{{ cellValue(row, col) }}</span>
							</ListCell>
							<ListCell class="relative z-10 flex-nowrap gap-1">
								<Button
									variant="ghost"
									:title="__('View details')"
									:aria-label="__('View details for {0}', [row.employee_name || row.name])"
									@click.stop="openRow(row)"
								>
									<Eye class="h-4 w-4" />
								</Button>
								<Button
									v-if="canDecide(row)"
									variant="ghost"
									theme="green"
									:title="row.approval_status === 'Approved' ? __('Finalize approval') : __('Approve')"
									:aria-label="row.approval_status === 'Approved' ? __('Finalize approval for {0}', [row.name]) : __('Approve {0}', [row.name])"
									:loading="busy === row.name"
									:disabled="!!busy"
									@click.stop="decide(row, true)"
								>
									<Check class="h-4 w-4" />
								</Button>
								<Button
									v-if="canDecide(row)"
									variant="ghost"
									theme="red"
									:title="__('Reject')"
									:aria-label="__('Reject {0}', [row.name])"
									:loading="busy === row.name"
									:disabled="!!busy"
									@click.stop="decide(row, false)"
								>
									<X class="h-4 w-4" />
								</Button>
								<ExpensePaymentButton :name="row.name" :status="row.status" :docstatus="row.docstatus"
									:approval-status="row.approval_status" @paid="runQuery" />
							</ListCell>
						</ListRow>
					</ListRows>
				</List>
			</div>
		</div>

		<div v-if="list.hasNextPage" class="flex justify-center pt-2">
			<Button variant="subtle" :loading="list.list.loading" @click="list.next()">
				{{ __("Load more") }}
			</Button>
		</div>
	</div>
</template>
