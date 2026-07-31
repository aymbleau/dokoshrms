<script setup>
// Inline CRUD for a Type/Category/Template config master, shown inside an area's
// Setup dialog. Lists existing records with edit/delete and an Add button; the
// add/edit form reuses the generic ResourceFormDialog (the master must be in the
// backend's _AREA_FORM_DOCTYPES allow-list).
import { ref, computed } from "vue";
import { createListResource, toast } from "frappe-ui";
import { Plus, Pencil, Trash2 } from "lucide-vue-next";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";

const props = defineProps({
	doctype: { type: String, required: true },
	// Display fields for each row; first is the primary label.
	fields: { type: Array, default: () => ["name"] },
});

const list = createListResource({
	doctype: props.doctype,
	fields: props.fields,
	orderBy: "modified desc",
	pageLength: 100,
	auto: true,
});
const rows = computed(() => list.data || []);

const showDialog = ref(false);
const editName = ref(null);
const busy = ref("");

function openNew() {
	editName.value = null;
	showDialog.value = true;
}
function openEdit(row) {
	editName.value = row.name;
	showDialog.value = true;
}
async function remove(row) {
	busy.value = row.name;
	try {
		await list.delete.submit(row.name);
		toast.success(__("Deleted"));
	} catch (e) {
		toast.error(list.delete.error?.messages?.[0] || __("Could not delete"));
	} finally {
		busy.value = "";
	}
}
function label(row) {
	return row[props.fields[0]] || row.name;
}
</script>

<template>
	<div class="space-y-3">
		<div class="flex items-center justify-between">
			<p class="text-sm text-ink-gray-5">
				{{ __("{0} item(s)", [rows.length]) }}
			</p>
			<Button variant="subtle" @click="openNew">
				<template #prefix><Plus class="h-4 w-4" /></template>
				{{ __("Add") }}
			</Button>
		</div>

		<AppEmptyState
			v-if="!rows.length && !list.loading"
			:title="__('No entries yet')"
			:description="__('Add the first one.')"
		/>
		<ul
			v-else
			class="divide-y divide-outline-gray-1 rounded-lg border border-outline-gray-2 bg-white"
		>
			<li
				v-for="row in rows"
				:key="row.name"
				class="flex items-center justify-between gap-2 px-3 py-2"
			>
				<span class="truncate text-sm text-ink-gray-8">{{ label(row) }}</span>
				<div class="flex items-center gap-1">
					<Button
						variant="ghost"
						:aria-label="`${__('Edit')} ${label(row)}`"
						@click="openEdit(row)"
					>
						<Pencil class="h-4 w-4 text-ink-gray-4" />
					</Button>
					<Button
						variant="ghost"
						theme="red"
						:aria-label="`${__('Delete')} ${label(row)}`"
						:loading="busy === row.name"
						@click="remove(row)"
					>
						<Trash2 class="h-4 w-4" />
					</Button>
				</div>
			</li>
		</ul>

		<ResourceFormDialog
			v-model="showDialog"
			:doctype="doctype"
			:name="editName"
			@submitted="list.reload()"
		/>
	</div>
</template>
