<script setup>
import { reactive, ref, computed, watch } from "vue";
import {
	Dialog,
	ErrorMessage,
	createResource,
	toast,
} from "frappe-ui";
import { Plus, Trash2 } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import { errorMessage } from "@/utils/errors";
import { resourceLoadState } from "@/utils/resourceLoadState";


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

	fieldVisibility: {
		type: Object,
		default: () => ({}),
	},

	fieldReadOnly: {
		type: Object,
		default: () => ({}),
	},

	// Per-fieldname overrides for the generic dialog: link search filters and
	// helper text rendered under the control (see ProfileFieldControl).
	fieldFilters: {
		type: Object,
		default: null,
	},

	// Per-fieldname link filters for child-table rows: `(row, parentForm) => filters`.
	childFieldFilters: {
		type: Object,
		default: null,
	},
	childFieldSearchMethods: {
		type: Object,
		default: null,
	},
	childTableLabels: {
		type: Object,
		default: null,
	},
	childTableVisibility: {
		type: Object,
		default: null,
	},
	childFieldVisibility: {
		type: Object,
		default: null,
	},
	childFieldLabels: {
		type: Object,
		default: null,
	},

	fieldHelp: {
		type: Object,
		default: null,
	},
});


const emit = defineEmits([
	"submitted",
]);


const form = reactive({});
const childForms = reactive({});

const error = ref("");
const schemaError = ref("");
const schemaReady = ref(false);
const schemaState = computed(() => resourceLoadState({
	loading: schema.loading,
	error: schemaError.value,
	loaded: schemaReady.value,
	hasData: !!schema.data,
}));
let schemaRequest = 0;
const fileUploading = ref(false);
const fileInput = ref(null);


const isEdit = computed(() => !!props.name);


const schema = createResource({
	url: "hrms.api.dokosrh.get_doctype_form_fields",
});


const scalarFields = computed(() =>
	schema.data?.fields || []
);


const childTables = computed(() =>
	(schema.data?.child_tables || []).filter(
		(table) => {
			if (props.doctype === "Appraisal") {
				const manualGoals = !!Number(form.rate_goals_manually);
				if (table.fieldname === "goals") return manualGoals;
				if (table.fieldname === "appraisal_kra") return !manualGoals;
			}
			return table.fieldname in (props.childTableVisibility || {})
				? props.childTableVisibility[table.fieldname]
				: !(props.doctype === "Expense Claim Type" && table.fieldname === "accounts");
		},
	)
);

function visibleChildFields(table) {
	const visibility = props.childFieldVisibility?.[table.fieldname];
	return table.columns.filter((field) =>
		!(visibility && field.fieldname in visibility) || visibility[field.fieldname]
	);
}

function childFieldDescriptor(field) {
	return {
		...field,
		label: props.childFieldLabels?.[field.fieldname] || field.label,
		read_only: props.readonly || field.read_only,
	};
}

function filtersFor(fieldname) {
	const filters = props.fieldFilters?.[fieldname];
	return typeof filters === "function" ? filters(form) : filters;
}


const saveDoc = createResource({
	url: "hrms.api.dokosrh.save_area_doc",
});


const displayFields = computed(() =>
	scalarFields.value
		.filter((field) => {
			if (!(field.fieldname in props.fieldVisibility))
				return true;

			const visibility = props.fieldVisibility[field.fieldname];
			return typeof visibility === "function" ? visibility(form) : visibility;
		})
		.map((field) => {
			const forcedReadOnly =
				props.fieldReadOnly[field.fieldname] === true;

			return {
				...field,
				reqd: Boolean(
					field.reqd || (field.mandatory_depends_on === "eval:doc.half_day" && form.half_day),
				),
				read_only:
					props.readonly ||
					forcedReadOnly ||
					field.read_only,
			};
		})
);


// The Attach field is filled by our custom uploader (onFileChange), not by
// the ProfileFieldControl grid. It's deliberately excluded from
// scalarFields server-side (_form_field_descriptors mirrors the My Profile
// dialog, which also handles Attach separately) — so it's read from its own
// "attach_field" key instead of scanned out of scalarFields, which will
// never contain it.
const attachField = computed(() => schema.data?.attach_field || null);


const dialogTitle = computed(() => {
	if (props.title)
		return props.title;

	if (props.readonly)
		return __("View {0}", [props.name]);

	return isEdit.value
		? __("Edit {0}", [props.name])
		: __("New {0}", [props.doctype]);
});


/*
 * Upload du fichier.
 *
 * Le fichier est envoyé immédiatement à Frappe.
 * L'URL retournée est ensuite placée dans le champ Attach du schéma
 * (quel que soit son fieldname réel).
 */
async function onFileChange(event) {
	const file = event.target.files?.[0];

	if (!file)
		return;

	fileUploading.value = true;
	error.value = "";

	try {
		const formData = new FormData();

		formData.append("file", file);
		formData.append("is_private", "1");

		const response = await fetch(
			"/api/method/upload_file",
			{
				method: "POST",
				body: formData,
				headers: {
					"X-Frappe-CSRF-Token":
						window.csrf_token,
				},
				credentials: "same-origin",
			}
		);

		const data = await response.json();

		if (!response.ok || data.exc) {
			throw new Error(
				data.exception ||
				data.exc_type ||
				__("Could not upload file")
			);
		}

		const fileUrl =
			data.message?.file_url ||
			data.message?.file;

		if (!fileUrl) {
			throw new Error(
				__("Could not determine uploaded file URL")
			);
		}

		/*
		 * C'est LA valeur importante : le champ Attach du doctype
		 * (peu importe son nom réel) doit recevoir cette URL.
		 */
		if (attachField.value) {
			form[attachField.value.fieldname] = fileUrl;
		}

		/*
		 * On garde aussi le nom pour l'affichage.
		 */
		form._file_name = file.name;

	} catch (e) {
		if (attachField.value) {
			form[attachField.value.fieldname] = null;
		}
		form._file_name = "";

		error.value =
			e.message ||
			__("Could not upload file");

	} finally {
		fileUploading.value = false;

		if (fileInput.value)
			fileInput.value.value = "";
	}
}


/*
 * Load schema every time dialog opens OR doctype changes.
 */
async function loadSchema() {
	const request = ++schemaRequest;
	const doctype = props.doctype;
	if (!open.value || !doctype) return;
	schemaReady.value = false;
	schemaError.value = "";
	error.value = "";
	schema.data = null;
	try {
		await schema.fetch({ doctype, name: props.name || undefined });
		if (request !== schemaRequest) return;

		for (const k of Object.keys(form))
			delete form[k];

		for (const f of scalarFields.value) {
			form[f.fieldname] =
				f.value ??
				props.defaults[f.fieldname] ??
				f.default ??
				null;
		}

		if (attachField.value) {
			form[attachField.value.fieldname] =
				attachField.value.value ??
				props.defaults[attachField.value.fieldname] ??
				null;
		}

		/*
		 * Les champs internes ne doivent pas être envoyés
		 * comme valeurs du DocType.
		 */
		form._file_name = "";

		for (const k of Object.keys(childForms))
			delete childForms[k];

		for (const t of childTables.value) {
			childForms[t.fieldname] =
				(t.rows || []).map((r) => ({
					...r,
				}));
		}
		schemaReady.value = true;
	} catch (e) {
		if (request === schemaRequest) {
			schema.data = null;
			schemaError.value = errorMessage(e) || __("Could not load this form. Please try again.");
		}
	}
}

watch([open, () => props.doctype], ([isOpen]) => {
	if (isOpen) loadSchema();
	else schemaRequest++;
}, { immediate: true });


function blankRow(table) {
	return {
		...Object.fromEntries(
			table.columns.map((c) => [c.fieldname, null])
		),
		...(table.defaults || {}),
	};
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
	if (!schemaReady.value || !schema.data) {
		error.value = __("The form is not ready. Please reload it before saving.");
		return;
	}
	if (props.doctype === "Leave Application" && form.half_day && !form.half_day_type) {
		error.value = __("Half Day Type is required");
		return;
	}

	if (
		attachField.value &&
		!form[attachField.value.fieldname]
	) {
		error.value = __(
			"Please choose a file before saving."
		);

		return;
	}

	if (fileUploading.value) {
		error.value = __(
			"Please wait for the file upload to finish."
		);

		return;
	}

	try {
		const values = {};

		for (const f of scalarFields.value) {
			if (!f.read_only) {
				values[f.fieldname] =
					form[f.fieldname];
			}
		}

		// Not in scalarFields (see attachField above) — added explicitly, or
		// the upload silently never reaches the server.
		if (attachField.value && !attachField.value.read_only) {
			values[attachField.value.fieldname] =
				form[attachField.value.fieldname];
		}

		delete values._file_name;

		const children = {};

		for (const t of childTables.value) {
			if (!t.read_only) {
				children[t.fieldname] = (childForms[t.fieldname] || []).filter(
					(row) =>
						Object.values(row).some(
							(value) => value !== null && value !== undefined && value !== ""
						)
				);
			}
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

	} catch (e) {
		error.value =
			saveDoc.error?.messages?.[0] ||
			saveDoc.error?.message ||
			e?.message ||
			__("Could not save");
	}
}
</script>

<template>

	<Dialog v-model="open" :title="dialogTitle" size="3xl">

		<template #default>

			<div v-if="schemaState === 'loading'" class="py-8 text-center text-ink-gray-5">
				{{ __("Loading…") }}
			</div>
			<div v-else-if="schemaState === 'error'" class="space-y-3 py-6">
				<ErrorMessage :message="schemaError" />
				<div class="flex justify-center">
					<Button :loading="schema.loading" @click="loadSchema">{{ __("Try again") }}</Button>
				</div>
			</div>

			<div v-else-if="schemaState === 'ready'" class="space-y-6">

				<!-- Champs du document -->
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">

					<template v-for="field in displayFields" :key="field.fieldname">

						<!--
							Le champ Attach est géré par notre
							uploader ci-dessous.
						-->
						<ProfileFieldControl v-if="field.fieldtype !== 'Attach'" :field="field"
							v-model="form[field.fieldname]"
							:filters="filtersFor(field.fieldname)"
							:description="fieldHelp?.[field.fieldname]" />

					</template>

				</div>


				<!--
					UPLOAD DU FICHIER
					Affiché dès que le schéma expose un champ Attach,
					quel que soit son fieldname réel — plus limité à
					"Employee Vault Document" en dur.
				-->
				<div v-if="
					attachField &&
					!attachField.read_only &&
					!readonly
				" class="space-y-1.5">

					<label class="block text-p-sm-medium text-ink-gray-7">
						{{ attachField.label || __("File") }}

						<span v-if="attachField.reqd" class="text-ink-red-6" aria-hidden="true">
							*
						</span>
					</label>


					<div class="rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3">

						<div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">

							<div class="min-w-0">

								<p v-if="form._file_name" class="truncate text-sm font-medium text-ink-gray-8">
									{{ form._file_name }}
								</p>

								<p v-else class="text-sm font-medium text-ink-gray-8">
									{{ __("No file selected") }}
								</p>


								<p class="text-xs text-ink-gray-5">
									{{ __("PDF, image or Word document") }}
								</p>


								<p v-if="fileUploading" class="mt-1 text-xs text-ink-gray-5">
									{{ __("Uploading…") }}
								</p>


								<p v-if="form[attachField.fieldname] && !fileUploading"
									class="mt-1 truncate text-xs text-ink-green-6">
									{{ __("File uploaded successfully") }}
								</p>

							</div>


							<label
								class="inline-flex shrink-0 cursor-pointer items-center justify-center rounded px-3 py-1.5 text-sm font-medium text-ink-gray-8 transition hover:bg-surface-gray-2"
								:class="{
									'pointer-events-none opacity-50':
										fileUploading
								}">

								<input ref="fileInput" type="file" class="sr-only"
									accept=".pdf,.jpg,.jpeg,.png,.gif,.webp,.doc,.docx" :disabled="fileUploading ||
										readonly
										" @change="onFileChange" />

								{{ __("Choose file") }}

							</label>

						</div>

					</div>

				</div>


				<!-- Child tables -->
				<fieldset v-for="table in childTables" :key="table.fieldname"
					class="rounded-lg border border-outline-gray-2 p-3">

					<legend class="px-1 text-sm font-semibold text-ink-gray-7">
						{{ childTableLabels?.[table.fieldname] || table.label }}
					</legend>


					<div
						v-if="table.fieldname === 'accounts' && visibleChildFields(table).length"
						class="mb-2 flex items-end gap-2"
					>
						<div class="hidden flex-1 grid-cols-1 gap-2 sm:grid sm:grid-cols-3">
							<div
								v-for="col in visibleChildFields(table)"
								:key="col.fieldname"
								class="text-xs font-medium text-ink-gray-6"
							>
								{{ childFieldDescriptor(col).label }}
							</div>
						</div>
						<div class="w-9 shrink-0" />
					</div>

					<div v-for="(row, idx) in childForms[table.fieldname]" :key="idx" class="mb-2 flex items-end gap-2">

						<div class="grid min-w-0 flex-1 grid-cols-1 gap-2 sm:grid-cols-2">

							<ProfileFieldControl
								v-for="col in visibleChildFields(table)"
								:key="col.fieldname"
								:field="childFieldDescriptor(col)"
								v-model="row[col.fieldname]"
								:filters="childFieldFilters?.[col.fieldname]?.(row, form)"
								:search-method="childFieldSearchMethods?.[col.fieldname]"
								:hide-label-on-desktop="table.fieldname === 'accounts'"
							/>

						</div>


						<Button v-if="!readonly" variant="ghost" theme="red" @click="removeRow(table, idx)">
							<Trash2 class="h-4 w-4" />
						</Button>

					</div>


					<Button v-if="!readonly" variant="subtle" @click="addRow(table)">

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


				<Button v-if="!readonly && !schemaError" variant="solid" :loading="saveDoc.loading ||
					fileUploading
					" :disabled="!schemaReady || schema.loading || fileUploading" @click="save">
					{{ isEdit ? __("Save") : __("Create") }}
				</Button>

			</div>

		</template>

	</Dialog>

</template>
