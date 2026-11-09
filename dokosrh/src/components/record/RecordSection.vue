<script setup>
// One section of a record page: a heading, its fields, and inline editing.
//
// Read mode is a definition list; edit mode swaps the same fields for
// ProfileFieldControl inputs. The section owns its draft and reports only the
// fields the user actually CHANGED — that keeps save_area_doc's clamp working on
// the smallest possible payload and narrows the window in which two people
// editing two sections could collide.
import { computed, nextTick, reactive, ref, watch } from "vue";
import { ErrorMessage } from "frappe-ui";
import { Pencil } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import RecordFieldView from "@/components/record/RecordFieldView.vue";
import { isVisible } from "@/utils/dependsOn";

const props = defineProps({
	section: { type: Object, required: true },
	record: { type: Object, required: true },
	// Whether an Edit affordance is offered at all (docstatus 0 + write permission).
	editable: { type: Boolean, default: false },
	editing: { type: Boolean, default: false },
	saving: { type: Boolean, default: false },
	error: { type: String, default: "" },
	statusField: { type: String, default: "" },
	lockedFields: { type: Array, default: () => [] },
});

const emit = defineEmits(["edit", "cancel", "save"]);

const draft = reactive({});
const seed = ref({});
const errorBox = ref(null);

// Values that depends_on expressions are evaluated against: the draft while
// editing (so toggling a Check reveals its dependent field immediately), the
// stored values otherwise.
const contextValues = computed(() => {
	if (props.editing) return draft;
	return Object.fromEntries(props.section.fields.map((f) => [f.fieldname, f.value]));
});

const visibleFields = computed(() =>
	props.section.fields.filter((f) => isVisible(f, contextValues.value)),
);

const dirty = computed(() => Object.keys(draft).some((k) => draft[k] !== seed.value[k]));

// A field is writable here only if the server says the caller may write it AND
// the SPA has an editor for its fieldtype (Rating/Attach have none).
const canWrite = (field) =>
	field.editable && !field.read_only && !props.lockedFields.includes(field.fieldname);

function startEditing() {
	for (const key of Object.keys(draft)) delete draft[key];
	for (const field of props.section.fields) draft[field.fieldname] = field.value ?? null;
	seed.value = { ...draft };
}

watch(
	() => props.editing,
	(on) => {
		if (on) startEditing();
	},
	{ immediate: true },
);

// Frappe reports validation failures as _server_messages, not keyed by field, so
// there is one error per section rather than one per input. Move focus to it.
watch(
	() => props.error,
	async (message) => {
		if (!message) return;
		await nextTick();
		errorBox.value?.focus?.();
	},
);

function save() {
	const values = {};
	for (const field of props.section.fields) {
		if (canWrite(field) && draft[field.fieldname] !== seed.value[field.fieldname]) {
			values[field.fieldname] = draft[field.fieldname];
		}
	}
	if (!Object.keys(values).length) {
		emit("cancel");
		return;
	}
	emit("save", { key: props.section.key, values });
}

defineExpose({ dirty });
</script>

<template>
	<section class="rounded-5 border border-outline-gray-1 bg-surface-white">
		<!-- The header row always renders: it carries the Edit button, so hiding it
		     when a section has no label (the pre-break "_main" group, which is most
		     doctypes' first section) made those fields silently uneditable. -->
		<div
			class="flex items-center justify-between gap-2 border-b border-outline-gray-1 px-4 py-2.5"
		>
			<h3 class="truncate text-sm font-medium text-ink-gray-9">
				{{ section.label || __("Details") }}
			</h3>
			<div class="flex items-center gap-2">
				<Button
					v-if="editable && !editing"
					variant="ghost"
					:aria-label="__('Edit {0}', [section.label || __('details')])"
					@click="emit('edit', section.key)"
				>
					<template #prefix><Pencil class="h-3.5 w-3.5" /></template>
					{{ __("Edit") }}
				</Button>
				<template v-if="editing">
					<Button :disabled="saving" @click="emit('cancel')">{{ __("Cancel") }}</Button>
					<Button variant="solid" :loading="saving" @click="save">{{
						__("Save")
					}}</Button>
				</template>
			</div>
		</div>

		<!-- Read mode -->
		<dl v-if="!editing" class="divide-y divide-outline-gray-1">
			<div
				v-for="field in visibleFields"
				:key="field.fieldname"
				class="flex items-start justify-between gap-3 px-4 py-2.5"
			>
				<dt class="w-2/5 shrink-0 truncate text-sm text-ink-gray-5" :title="field.label">
					{{ field.label }}
				</dt>
				<dd class="min-w-0 flex-1 text-sm font-medium text-ink-gray-9">
					<RecordFieldView
						:field="field"
						:record="record"
						:as-status="field.fieldname === statusField"
					/>
				</dd>
			</div>
		</dl>

		<!-- Edit mode -->
		<div v-else class="space-y-3 p-3">
			<div class="grid grid-cols-1 gap-x-3 gap-y-2 sm:grid-cols-2 2xl:grid-cols-3">
				<ProfileFieldControl
					v-for="field in visibleFields"
					:key="field.fieldname"
					v-model="draft[field.fieldname]"
					:field="canWrite(field) ? field : { ...field, read_only: true }"
				/>
			</div>
			<ErrorMessage
				v-if="error"
				ref="errorBox"
				role="alert"
				tabindex="-1"
				:message="error"
				class="focus:outline-none"
			/>
		</div>
	</section>
</template>
