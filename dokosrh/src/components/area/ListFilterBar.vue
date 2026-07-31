<script setup>
// The filter editor for an area list tab: one row per condition
// ({ fieldname, operator, value }), edited with the same controls the create/edit
// dialog uses so a Link filter gets a real record picker and a Select filter gets
// the doctype's own choices.
//
// Fields come from the server schema (hrms.api.dokosrh.get_doctype_form_fields),
// which is already restricted to what the caller may READ — so this bar can never
// offer a filter on a field its user cannot see.
//
// v-model is the array of rows; ResourceListTab owns turning it into a query.
import { computed, nextTick, ref } from "vue";
import { FormControl } from "frappe-ui";
import { Plus, X } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import { blankFilter, needsValue, operatorLabel, operatorsFor } from "@/utils/listFilters";

const props = defineProps({
	// Field descriptors: { fieldname, label, fieldtype, options, … }
	fields: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
});

const rows = defineModel({ type: Array, default: () => [] });

const rowEls = ref([]);
const footerEl = ref(null);

const byName = computed(() => Object.fromEntries(props.fields.map((f) => [f.fieldname, f])));

const fieldOptions = computed(() =>
	props.fields.map((f) => ({ label: f.label || f.fieldname, value: f.fieldname })),
);

function fieldOf(row) {
	return byName.value[row.fieldname] || null;
}

function operatorOptions(row) {
	const fieldtype = fieldOf(row)?.fieldtype;
	return operatorsFor(fieldtype).map((op) => ({
		label: operatorLabel(op, fieldtype),
		value: op,
	}));
}

// The descriptor handed to ProfileFieldControl for the value. Two adjustments:
// a "contains" match is free text even on a Link or Select, and the control must
// be enabled even when the underlying field is read-only on the form.
function valueField(row) {
	const field = fieldOf(row);
	const label = __("Value");
	if (!field) return { fieldname: "value", label, fieldtype: "Data" };
	if (row.operator === "like" || row.operator === "not like") {
		return { fieldname: field.fieldname, label, fieldtype: "Data" };
	}
	return { ...field, label, reqd: 0, read_only: 0 };
}

const CHECK_OPTIONS = () => [
	{ label: __("Yes"), value: "1" },
	{ label: __("No"), value: "0" },
];

// Changing the field can invalidate the operator (a Date has no "contains"), and
// the old value is meaningless against the new field either way. The new
// fieldname is taken from the event rather than from the row: v-model writes it
// too, but this must not depend on which handler the compiler runs first.
function onFieldChange(row, fieldname) {
	row.fieldname = fieldname;
	const operators = operatorsFor(fieldOf(row)?.fieldtype);
	if (!operators.includes(row.operator)) row.operator = operators[0];
	row.value = null;
}

async function addRow() {
	rows.value = [...rows.value, blankFilter(props.fields[0])];
	await nextTick();
	// Land the caret in the row that was just added rather than at the top.
	rowEls.value[rows.value.length - 1]?.querySelector("select, input")?.focus();
}

async function removeRow(index) {
	rows.value = rows.value.filter((_, i) => i !== index);
	await nextTick();
	// The removed row took the focus with it; put it somewhere predictable.
	footerEl.value?.querySelector("button")?.focus();
}
</script>

<template>
	<div
		role="group"
		:aria-label="__('Filters')"
		class="rounded-lg border border-gray-200 bg-white p-3"
	>
		<p v-if="loading && !fields.length" class="py-2 text-sm text-gray-500">
			{{ __("Loading…") }}
		</p>

		<template v-else>
			<p v-if="!rows.length" class="pb-2 text-sm text-gray-500">
				{{ __("No filter applied. Add one to narrow this list.") }}
			</p>

			<ul v-else class="space-y-2">
				<li
					v-for="(row, index) in rows"
					:key="index"
					:ref="(el) => (rowEls[index] = el)"
					class="flex flex-wrap items-end gap-2"
				>
					<FormControl
						v-model="row.fieldname"
						type="select"
						:label="__('Field')"
						:options="fieldOptions"
						class="w-48"
						@update:model-value="(value) => onFieldChange(row, value)"
					/>

					<FormControl
						v-model="row.operator"
						type="select"
						:label="__('Condition')"
						:options="operatorOptions(row)"
						class="w-44"
					/>

					<div v-if="needsValue(row.operator)" class="w-56">
						<FormControl
							v-if="fieldOf(row)?.fieldtype === 'Check'"
							v-model="row.value"
							type="select"
							:label="__('Value')"
							:options="CHECK_OPTIONS()"
						/>
						<ProfileFieldControl v-else v-model="row.value" :field="valueField(row)" />
					</div>

					<Button
						variant="ghost"
						:aria-label="__('Remove this filter')"
						@click="removeRow(index)"
					>
						<template #icon><X class="h-4 w-4" /></template>
					</Button>
				</li>
			</ul>

			<div ref="footerEl" class="pt-2">
				<Button variant="subtle" :disabled="!fields.length" @click="addRow">
					<template #prefix><Plus class="h-4 w-4" /></template>
					{{ __("Add filter") }}
				</Button>
			</div>
		</template>
	</div>
</template>
