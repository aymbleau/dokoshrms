<script setup>
// Generic create/edit dialog for the long tail of area doctypes/masters. Fetches
// the editable schema (scalars + child tables) from hrms.api.dokosrh.
// get_doctype_form_fields and renders it with ProfileFieldControl, including inline
// editable grids for child tables. Saves via the permission-checked save_area_doc
// (full-doc, preserves untouched fields). Submitted records open read-only.
//
// Contract:
// v-model:open, :doctype, :name (null = create), :defaults, :readonly, @submitted.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, ErrorMessage, createResource, toast } from "frappe-ui";
import { Plus, Trash2 } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";


const open = defineModel({
	type: Boolean,
	default: false,
});


const props = defineProps({
	doctype: {
		type: String,
		required: true,
	},

	name: {
		type: String,
		default: null,
	},

	title: {
		type: String,
		default: "",
	},

	defaults: {
		type: Object,
		default: () => ({}),
	},

	readonly: {
		type: Boolean,
		default: false,
	},
});


const emit = defineEmits([
	"submitted",
]);


const form = reactive({});

const childForms = reactive({});

const error = ref("");


const isEdit = computed(() => !!props.name);



const schema = createResource({
	url: "hrms.api.dokosrh.get_doctype_form_fields",
});


const scalarFields = computed(() =>
	schema.data?.fields || []
);


const childTables = computed(() =>
	schema.data?.child_tables || []
);



const saveDoc = createResource({
	url: "hrms.api.dokosrh.save_area_doc",
});



const displayFields = computed(() =>
	scalarFields.value.map((f) =>
		props.readonly
			? { ...f, read_only: true }
			: f
	)
);



const dialogTitle = computed(() => {

	if (props.title)
		return props.title;


	if (props.readonly)
		return __("View {0}", [
			props.name,
		]);


	return isEdit.value
		? __("Edit {0}", [props.name])
		: __("New {0}", [props.doctype]);

});





// Load schema every time dialog opens OR doctype becomes available.
watch(
	[
		open,
		() => props.doctype,
	],

	async ([isOpen, doctype]) => {

		if (!isOpen || !doctype)
			return;


		error.value = "";


		await schema.fetch({
			doctype,
			name: props.name || undefined,
		});

		for (const k of Object.keys(form))
			delete form[k];



		for (const f of scalarFields.value) {

			form[f.fieldname] =
				f.value ??
				props.defaults[f.fieldname] ??
				null;

		}



		for (const k of Object.keys(childForms))
			delete childForms[k];



		for (const t of childTables.value) {

			childForms[t.fieldname] =
				(t.rows || []).map((r) => ({
					...r,
				}));

		}

	},
	{
		immediate: true,
	}
);





function blankRow(table) {

	return Object.fromEntries(
		table.columns.map((c) => [
			c.fieldname,
			null,
		])
	);

}



function addRow(table) {

	childForms[table.fieldname].push(
		blankRow(table)
	);

}



function removeRow(table, idx) {

	childForms[table.fieldname].splice(
		idx,
		1
	);

}





async function save() {

	error.value = "";

	try {

		const values = {};


		for (const f of scalarFields.value) {

			if (!f.read_only)
				values[f.fieldname] = form[f.fieldname];

		}



		const children = {};

		for (const t of childTables.value) {

			if (!t.read_only)
				children[t.fieldname] =
					childForms[t.fieldname];

		}



		await saveDoc.submit({

			doctype: props.doctype,

			name: props.name || null,

			values,

			children,

		});



		toast.success(
			isEdit.value
				? __("Saved")
				: __("Created")
		);



		open.value = false;


		emit("submitted");


	}
	catch (e) {

		error.value =
			saveDoc.error?.messages?.[0] ||
			saveDoc.error?.message ||
			__("Could not save");

	}

}

</script>



<template>

	<Dialog
		v-model="open"
		:options="{
			title: dialogTitle,
			size: '3xl'
		}"
	>


		<template #body-content>

			<div
				v-if="schema.loading"
				class="py-8 text-center text-ink-gray-5"
			>
				{{ __("Loading…") }}
			</div>



			<div
				v-else
				class="space-y-6"
			>


				<div
					class="grid grid-cols-1 gap-4 sm:grid-cols-2"
				>

					<ProfileFieldControl
						v-for="field in displayFields"
						:key="field.fieldname"
						:field="field"
						v-model="form[field.fieldname]"
					/>

				</div>




				<fieldset
					v-for="table in childTables"
					:key="table.fieldname"
					class="rounded-lg border border-outline-gray-2 p-3"
				>


					<legend class="px-1 text-sm font-semibold text-ink-gray-7">
						{{ table.label }}
					</legend>




					<div
						v-for="(row, idx) in childForms[table.fieldname]"
						:key="idx"
						class="mb-2 flex items-end gap-2"
					>


						<div
							class="grid flex-1 grid-cols-1 gap-2 sm:grid-cols-3"
						>

							<ProfileFieldControl
								v-for="col in table.columns"
								:key="col.fieldname"
								:field="readonly
									? { ...col, read_only: true }
									: col"
								v-model="row[col.fieldname]"
							/>

						</div>



						<Button
							v-if="!readonly"
							variant="ghost"
							theme="red"
							@click="removeRow(table, idx)"
						>

							<Trash2 class="h-4 w-4" />

						</Button>


					</div>




					<Button
						v-if="!readonly"
						variant="subtle"
						@click="addRow(table)"
					>

						<template #prefix>
							<Plus class="h-4 w-4" />
						</template>

						{{ __("Add row") }}

					</Button>


				</fieldset>




				<ErrorMessage :message="error" />


			</div>


		</template>





		<template #actions>

			<div class="flex justify-end gap-2">

				<Button @click="open = false">
					{{ readonly ? __("Close") : __("Cancel") }}
				</Button>



				<Button
					v-if="!readonly"
					variant="solid"
					:loading="saveDoc.loading"
					@click="save"
				>
					{{ isEdit ? __("Save") : __("Create") }}
				</Button>


			</div>


		</template>


	</Dialog>


</template>