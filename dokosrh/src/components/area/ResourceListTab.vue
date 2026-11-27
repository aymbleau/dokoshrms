<script setup>
// A transaction/master list tab inside an AreaPage. Owns a createListResource for
// its doctype and renders a clean table (matching the app's row styling).
//
// The list is searchable, filterable and sortable: a free-text box across the
// doctype's searchable columns, a CRM-style ListFilter popover over ANY queryable
// field, and column headers that toggle the sort. All three are applied
// SERVER-side through the list resource — a tab shows one page of rows, so
// narrowing the loaded page would quietly lie about the rest. The tab's own
// `config.filters` stay in force underneath whatever the user adds.
//
// Creation opens a dialog — a bespoke component when the flow is rich, otherwise
// the generic ResourceFormDialog. Clicking a row NAVIGATES to that record's page
// (so records have a URL, a back button and room for related context). Doctypes
// without a page yet fall back to opening the dialog in edit mode.
//
// Config shape:
//   { doctype, fields, columns:[{key,label,type?,format?}], statusField,
//     filters, orderBy, dialog?, newLabel?, getRowRoute?, rowOpensDialog? }
import { ref, computed, onBeforeUnmount, onMounted, watch } from "vue";
import { createListResource } from "frappe-ui";
import { Plus, Search } from "lucide-vue-next";
import {
	List,
	ListCell,
	ListHeader,
	ListHeaderCellSort,
	ListRow,
	ListRows,
} from "frappe-ui/list";
import StatusBadge from "@/components/StatusBadge.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ListFilter from "@/components/area/ListFilter.vue";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { detailRoute, hasDetailPage } from "@/utils/recordRoute";
import { fetchListViewFields, isSchemaLoading, listViewFields } from "@/data/listViewFields";
import { activeFilterCount, toFrappeFilters, toSearchFilters } from "@/utils/listFilters";
import { formatDate, formatAmount, formatNumber } from "@/utils/format";
import { isEndAlignedColumn, listColumnAlignmentClass } from "@/utils/listAlignment";
import { useRoute, useRouter } from "vue-router";

const props = defineProps({
	config: { type: Object, required: true },
});

const route = useRoute();
const router = useRouter();

// Always fetch docstatus so submitted records can open read-only (set_value fails
// on them); de-duplicate if the config already requested it.
const listFields = (config) => [...new Set([...(config.fields || ["name"]), "docstatus"])];

const search = ref("");

function getRouteFilters() {
    const filters = [];

    Object.entries(route.query).forEach(([fieldname, value]) => {
        if (value == null || value === "") return;

        const normalizedValue = Array.isArray(value)
            ? value[0]
            : value;

        // Navigation interne : ce ne sont pas des filtres
        if (fieldname === "tab" || fieldname === "new") {
            return;
        }

        // Filtre spécial : année
        if (fieldname === "year") {
            const year = Number(normalizedValue);

            if (!Number.isNaN(year)) {
                filters.push({
                    fieldname: "start_time",
                    operator: ">=",
                    value: `${year}-01-01 00:00:00`,
                });

                filters.push({
                    fieldname: "start_time",
                    operator: "<=",
                    value: `${year}-12-31 23:59:59`,
                });
            }

            return;
        }

        filters.push({
            fieldname,
            operator: "=",
            value: normalizedValue,
        });
    });

    return filters;
}

function getInitialFilters() {
	const routeFilters = getRouteFilters();
	const routeFields = new Set(routeFilters.map((filter) => filter.fieldname));
	const configured = props.config.defaultFilters;
	const defaults = typeof configured === "function" ? configured() : configured || [];
	return [
		...defaults
			.filter((filter) => !routeFields.has(filter.fieldname))
			.map((filter) => ({ ...filter })),
		...routeFilters,
	];
}

const filterRows = ref(getInitialFilters());

// null field = the tab's configured order; a column click overrides it.
const sort = ref({ field: null, direction: "desc" });

const defaultOrderBy = computed(() => props.config.orderBy || "modified desc");
const orderBy = computed(() =>
	sort.value.field ? `${sort.value.field} ${sort.value.direction}` : defaultOrderBy.value,
);
const queryFilters = computed(() => toFrappeFilters(props.config.filters, filterRows.value));
const filterCount = computed(() => activeFilterCount(filterRows.value));

// What the doctype may be queried and searched on. Loaded up front rather than
// lazily: the search box is useless until its columns are known.
const schema = computed(() => listViewFields(props.config.doctype));
const schemaLoading = computed(() => isSchemaLoading(props.config.doctype));

const searchFilters = computed(() =>
	toSearchFilters(search.value, schema.value?.search_fields || []),
);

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
const dialogComponent = computed(() => props.config.dialog || ResourceFormDialog);

// Fields offered as filters: the visible columns first (what the user is looking
// at), then every other queryable field the doctype has.
const filterFields = computed(() => {
	const fields = schema.value?.fields || [];
	if (!fields.length) return [];
	const rank = new Map(columns.value.map((col, index) => [col.key, index]));
	return [...fields].sort(
		(a, b) =>
			(rank.get(a.fieldname) ?? Number.MAX_SAFE_INTEGER) -
			(rank.get(b.fieldname) ?? Number.MAX_SAFE_INTEGER),
	);
});

const quickFilterFields = computed(() => {
	const definitions = props.config.quickFilters || [];
	return definitions
		.map((definition) => {
			const field = filterFields.value.find((item) => item.fieldname === definition.fieldname);
			return field
				? {
					...field,
					label: definition.label || field.label,
					filterPlaceholder: definition.label || field.label,
				}
				: null;
		})
		.filter(Boolean);
});

function quickFilterValue(fieldname) {
	return filterRows.value.find((row) => row.fieldname === fieldname)?.value ?? "";
}

function setQuickFilter(fieldname, value) {
	const normalized = value?.value ?? value ?? "";
	const index = filterRows.value.findIndex((row) => row.fieldname === fieldname);
	if (normalized === "") {
		if (index !== -1) filterRows.value.splice(index, 1);
		return;
	}
	if (index === -1) {
		filterRows.value.push({ fieldname, operator: "=", value: normalized });
	} else {
		filterRows.value[index] = { ...filterRows.value[index], operator: "=", value: normalized };
	}
}

const sortFieldOptions = computed(() => {
	const configured = props.config.sortFields;
	const fields = configured?.length
		? configured
			.map((fieldname) => filterFields.value.find((field) => field.fieldname === fieldname))
			.filter(Boolean)
		: columns.value
			.map((col) => filterFields.value.find((field) => field.fieldname === col.key))
			.filter(Boolean);
	return [
		{ label: __('Default order'), value: '' },
		...fields.map((field) => ({
			label: field.label || field.fieldname,
			value: field.fieldname,
		})),
	];
});

function setSortField(fieldname) {
	sort.value = fieldname
		? { field: fieldname, direction: sort.value.direction }
		: { field: null, direction: 'desc' };
}

// Every trigger below funnels through ONE timer, so a tab switch — which changes
// the doctype, the order AND the filters at once — still issues a single request.
let queryTimer = null;
// What the list currently holds. Adding a blank filter row, or reopening a tab on
// the same query, must not cost a round trip.
let lastQuery = querySignature();

function querySignature() {
	return JSON.stringify([
		props.config.doctype,
		listFields(props.config),
		queryFilters.value,
		searchFilters.value,
		orderBy.value,
	]);
}

function runQuery() {
	queryTimer = null;
	const signature = querySignature();
	if (signature === lastQuery) return;
	lastQuery = signature;
	list.doctype = props.config.doctype;
	list.fields = listFields(props.config);
	list.filters = queryFilters.value;
	list.orFilters = searchFilters.value;
	list.orderBy = orderBy.value;
	list.start = 0;
	list.reload();
}

function scheduleQuery(delay) {
	clearTimeout(queryTimer);
	queryTimer = setTimeout(runQuery, delay);
}

// Reload when switching between tabs that reuse this component instance. The
// view resets with it: a filter on the previous doctype's fields is meaningless.
watch(
	() => props.config.doctype,
	(doctype) => {
		filterRows.value = [];
		sort.value = { field: null, direction: "desc" };
		search.value = "";
		fetchListViewFields(doctype);
		scheduleQuery(0);
		filterRows.value = getInitialFilters();
	},
);

onMounted(() => fetchListViewFields(props.config.doctype));

// Sorting is a discrete click and should feel immediate; a filter value or a
// search term is typed, so those wait for a pause rather than querying on every
// keystroke. The search term settles faster: it is the one people watch.
watch(orderBy, () => scheduleQuery(0));
watch(queryFilters, () => scheduleQuery(350));
watch(searchFilters, () => scheduleQuery(250));

onBeforeUnmount(() => clearTimeout(queryTimer));

const isNarrowed = computed(
	() => !!(filterCount.value || search.value.trim() || sort.value.field),
);

function resetView() {
	filterRows.value = [];
	sort.value = { field: null, direction: "desc" };
	search.value = "";
}

function toggleSort(col) {
	sort.value =
		sort.value.field === col.key
			? { field: col.key, direction: sort.value.direction === "asc" ? "desc" : "asc" }
			: { field: col.key, direction: "asc" };
}

const showDialog = ref(false);
const editName = ref(null);
const editReadonly = ref(false);

// Optional per-field overrides from the tab config (link filters, helper text)
// for the generic create/edit dialog. Only bound when present so bespoke
// dialogs never receive props they don't declare.
const dialogExtras = computed(() => {
	const configured = props.config.dialogProps || {};
	const defaults =
		typeof configured.defaults === "function"
			? configured.defaults(route.query)
			: configured.defaults;

	return {
		...configured,
		...(defaults && { defaults }),
		...(props.config.fieldFilters && { fieldFilters: props.config.fieldFilters }),
		...(props.config.fieldHelp && { fieldHelp: props.config.fieldHelp }),
	};
});

function openNew() {
	editName.value = null;
	editReadonly.value = false;
	showDialog.value = true;
}

function openRow(row) {
	// An explicit route wins (People → Employees goes to the Employee file, not
	// to the generic record page).
	if (props.config.getRowRoute) {
		router.push(props.config.getRowRoute(row));
		return;
	}
	if (!props.config.rowOpensDialog && hasDetailPage(props.config.doctype)) {
		router.push(detailRoute(props.config.doctype, row.name));
		return;
	}
	editName.value = row.name;
	// Submitted documents can't be edited via set_value/save — open them read-only.
	editReadonly.value = row.docstatus === 1;
	showDialog.value = true;
}

function onSubmitted() {
	list.reload();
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

watch(
    () => route.query,
    (query) => {
		filterRows.value = getInitialFilters();
        sort.value = { field: null, direction: "desc" };
        search.value = "";

        scheduleQuery(0);
    },
    { deep: true },
);

watch(
    () => route.query.new,
    (value) => {
        if (value === "1") {
            openNew();

            const query = { ...route.query };
            delete query.new;

            router.replace({
                query,
            });
        }
    },
    { immediate: true },
);
</script>

<template>
	<div class="min-w-0 space-y-3">
		<div class="flex min-w-0 flex-wrap items-center justify-between gap-2">
			<div class="flex min-w-0 flex-1 flex-wrap items-end gap-2">
				<div role="search" class="w-full sm:w-48">
					<FormControl v-model="search" type="text" size="sm" :placeholder="__('Search…')"
						:aria-label="__('Search this list')">
						<template #prefix>
							<Search class="h-4 w-4 text-ink-gray-5" />
						</template>
					</FormControl>
				</div>
				<div
					v-for="field in quickFilterFields"
					:key="field.fieldname"
					class="w-32"
				>
					<span v-if="field.fieldtype === 'Date'" class="mb-1 block text-xs text-ink-gray-5">
						{{ field.label }}
					</span>
					<ProfileFieldControl
						:field="{ ...field, reqd: 0, read_only: 0 }"
						:hide-label="field.fieldtype !== 'Link'"
						:model-value="quickFilterValue(field.fieldname)"
						@update:model-value="(value) => setQuickFilter(field.fieldname, value)"
					/>
				</div>
				<ListFilter v-model="filterRows" :fields="filterFields" :loading="schemaLoading" />
				<div v-if="config.allowFieldSort" class="w-32 shrink-0">
					<FormControl
						:model-value="sort.field || ''"
						type="select"
						size="sm"
						:aria-label="__('Sort by')"
						:placeholder="__('Sort by')"
						:options="sortFieldOptions"
						class="w-full"
						@update:model-value="setSortField"
					/>
				</div>
				<div v-if="config.allowFieldSort && sort.field" class="w-32 shrink-0">
					<FormControl
						v-model="sort.direction"
						type="select"
						size="sm"
						:aria-label="__('Direction')"
						:placeholder="__('Direction')"
						:options="[
							{ label: __('Ascending'), value: 'asc' },
							{ label: __('Descending'), value: 'desc' },
						]"
						class="w-full"
					/>
				</div>
				<Button v-if="isNarrowed" variant="ghost" @click="resetView">
					{{ __("Reset") }}
				</Button>
			</div>
			<!-- Creation is opt-out per tab (newLabel: false hides it); every
			     existing tab defines a string label and is unaffected. -->
			<Button v-if="config.newLabel !== false" variant="solid" @click="openNew">
				<template #prefix>
					<Plus class="h-4 w-4" />
				</template>
				{{ config.newLabel || __("New") }}
			</Button>
		</div>

		<!-- Searching, filtering and sorting change the table without moving focus. -->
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
			:description="config.newLabel || __('Create the first record to get started.')" />

		<div v-else class="min-w-0 overflow-hidden rounded-5 border border-outline-gray-1 bg-surface-white">
			<div class="divide-y divide-outline-gray-1 xl:hidden">
				<button
					v-for="row in rows"
					:key="row.name"
					type="button"
					class="block w-full min-w-0 p-4 text-left hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-outline-gray-3"
					@click="openRow(row)"
				>
					<span class="flex min-w-0 items-start justify-between gap-3">
						<span class="min-w-0 break-words font-medium text-ink-gray-9">{{ cellValue(row, columns[0]) || row.name }}</span>
						<StatusBadge
							v-if="config.statusField && columns[0]?.key === config.statusField"
							:status="row[config.statusField]"
							:doctype="config.doctype"
						/>
					</span>
					<span v-if="columns.length > 1" class="mt-3 grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
						<span v-for="col in columns.slice(1)" :key="col.key" class="flex min-w-0 flex-col gap-0.5">
							<span class="text-xs text-ink-gray-5">{{ col.label }}</span>
							<StatusBadge
								v-if="config.statusField && col.key === config.statusField"
								:status="row[col.key]"
								:doctype="config.doctype"
							/>
							<span v-else class="break-words text-sm text-ink-gray-8">{{ cellValue(row, col) }}</span>
						</span>
					</span>
				</button>
			</div>
			<div class="hidden overflow-x-auto xl:block">
				<List
					class="min-w-full w-full list-row-px-3 text-sm"
					:columns="columns.map(() => 'minmax(0, 1fr)')"
					:row-height="56"
				>
					<ListHeader>
						<ListHeaderCellSort
							v-for="col in columns"
							:key="col.key"
							:align="isEndAlignedColumn(col) ? 'end' : 'start'"
							:direction="sort.field === col.key ? sort.direction : null"
							@click="toggleSort(col)"
						>
							{{ col.label }}
						</ListHeaderCellSort>
					</ListHeader>
					<ListRows :items="rows" v-slot="{ item: row, value }">
						<ListRow
							:value="value"
							:aria-label="`${__('Open')} ${row[columns[0].key] || row.name}`"
							@click="openRow(row)"
						>
							<ListCell v-for="col in columns" :key="col.key" class="break-words text-ink-gray-8" :class="listColumnAlignmentClass(col)">
								<StatusBadge
									v-if="config.statusField && col.key === config.statusField"
									:status="row[col.key]"
									:doctype="config.doctype"
								/>
								<span v-else>{{ cellValue(row, col) }}</span>
							</ListCell>
						</ListRow>
					</ListRows>
				</List>
			</div>
		</div>

		<component :is="dialogComponent" v-model="showDialog" :doctype="config.doctype" :name="editName"
			:readonly="editReadonly" v-bind="dialogExtras" @submitted="onSubmitted" />
	</div>
</template>
