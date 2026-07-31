<script setup>
// A transaction/master list tab inside an AreaPage. Owns a createListResource for
// its doctype and renders a clean table (matching the app's row styling).
//
// Creation opens a dialog — a bespoke component when the flow is rich, otherwise
// the generic ResourceFormDialog. Clicking a row NAVIGATES to that record's page
// (so records have a URL, a back button and room for related context). Doctypes
// without a page yet fall back to opening the dialog in edit mode.
//
// Config shape:
//   { doctype, fields, columns:[{key,label,type?,format?}], statusField,
//     filters, orderBy, dialog?, newLabel?, getRowRoute?, rowOpensDialog? }
import { ref, computed, watch } from "vue";
import { useRouter } from "vue-router";
import { createListResource } from "frappe-ui";
import { Plus } from "lucide-vue-next";
import StatusBadge from "@/components/StatusBadge.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { hasRecordPage, recordRoute } from "@/utils/recordRoute";
import { formatDate, formatAmount, formatNumber } from "@/utils/format";

const props = defineProps({
	config: { type: Object, required: true },
});

const router = useRouter();

// Always fetch docstatus so submitted records can open read-only (set_value fails
// on them); de-duplicate if the config already requested it.
const listFields = (config) => [...new Set([...(config.fields || ["name"]), "docstatus"])];

const list = createListResource({
	doctype: props.config.doctype,
	fields: listFields(props.config),
	filters: props.config.filters || {},
	orderBy: props.config.orderBy || "modified desc",
	pageLength: 100,
	auto: true,
});

// Reload when switching between tabs that reuse this component instance.
watch(
	() => props.config.doctype,
	() => {
		list.doctype = props.config.doctype;
		list.fields = listFields(props.config);
		list.filters = props.config.filters || {};
		list.orderBy = props.config.orderBy || "modified desc";
		list.reload();
	},
);

const rows = computed(() => list.data || []);
const columns = computed(() => props.config.columns || [{ key: "name", label: __("Name") }]);
const dialogComponent = computed(() => props.config.dialog || ResourceFormDialog);

const showDialog = ref(false);
const editName = ref(null);
const editReadonly = ref(false);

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
	if (!props.config.rowOpensDialog && hasRecordPage(props.config.doctype)) {
		router.push(recordRoute(props.config.doctype, row.name));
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
</script>

<template>
	<div class="space-y-3">
		<div class="flex items-center justify-end">
			<Button variant="solid" @click="openNew">
				<template #prefix><Plus class="h-4 w-4" /></template>
				{{ config.newLabel || __("New") }}
			</Button>
		</div>

		<div v-if="list.loading && !rows.length" class="py-8 text-center text-gray-500">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!rows.length"
			icon="lucide-inbox"
			:title="__('Nothing here yet')"
			:description="config.newLabel || __('Create the first record to get started.')"
		/>

		<div v-else class="overflow-hidden rounded-lg border border-gray-200 bg-white">
			<table class="w-full text-sm">
				<thead>
					<tr
						class="border-b border-gray-200 bg-gray-50 text-left text-xs uppercase tracking-wide text-gray-500"
					>
						<th
							v-for="col in columns"
							:key="col.key"
							scope="col"
							class="px-3 py-2 font-medium"
						>
							{{ col.label }}
						</th>
					</tr>
				</thead>
				<tbody>
					<tr
						v-for="row in rows"
						:key="row.name"
						role="button"
						tabindex="0"
						:aria-label="`${__('Open')} ${row[columns[0].key] || row.name}`"
						class="cursor-pointer border-b border-gray-100 last:border-0 hover:bg-gray-50 focus:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="openRow(row)"
						@keydown.enter.prevent="openRow(row)"
						@keydown.space.prevent="openRow(row)"
					>
						<td v-for="col in columns" :key="col.key" class="px-3 py-2 text-gray-800">
							<StatusBadge
								v-if="config.statusField && col.key === config.statusField"
								:status="row[col.key]"
							/>
							<span v-else>{{ cellValue(row, col) }}</span>
						</td>
					</tr>
				</tbody>
			</table>
		</div>

		<component
			:is="dialogComponent"
			v-model="showDialog"
			:doctype="config.doctype"
			:name="editName"
			:readonly="editReadonly"
			@submitted="onSubmitted"
		/>
	</div>
</template>
