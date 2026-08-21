<script setup>
// The filter control for an area list tab, modelled on the CRM one: a Filter
// button carrying the active count, a popover holding one "Where … / And …" row
// per condition, a searchable field picker, and a clear-all next to the button.
//
// Fields come from hrms.api.dokosrh.get_list_view_fields — every queryable field
// of the doctype, not just the columns on screen, and already narrowed to the
// caller's readable set, so this can never offer a filter that probes a value its
// user is not allowed to see.
//
// Where it departs from CRM: each control keeps a real <label> instead of a
// placeholder. Three labelled controls per row cost a little height, but a
// placeholder disappears the moment you type into it and is not an accessible
// name.
//
// v-model is the array of `{ fieldname, operator, value }` rows; ResourceListTab
// owns turning them into a query.
import { computed, nextTick, ref } from "vue";
import { Autocomplete, FormControl, Popover } from "frappe-ui";
import { ListFilter as ListFilterIcon, Plus, X } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import {
	activeFilterCount,
	blankFilter,
	operatorLabel,
	operatorsFor,
	timespanOptions,
	valueKind,
} from "@/utils/listFilters";

const props = defineProps({
	// Field descriptors: { fieldname, label, fieldtype, options, … }
	fields: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
});

const rows = defineModel({ type: Array, default: () => [] });

const rowEls = ref([]);
const footerEl = ref(null);

const byName = computed(() => Object.fromEntries(props.fields.map((f) => [f.fieldname, f])));
const count = computed(() => activeFilterCount(rows.value));

const fieldOptions = computed(() =>
	props.fields.map((f) => ({ label: f.label || f.fieldname, value: f.fieldname })),
);

// A field already in use is dropped from the "Add filter" picker — two conditions
// on one field are legitimate, but offering it is never what someone means next.
const unusedFieldOptions = computed(() => {
	const used = new Set(rows.value.map((row) => row.fieldname));
	return fieldOptions.value.filter((option) => !used.has(option.value));
});

function fieldOf(row) {
	return byName.value[row.fieldname] || null;
}

function operatorOptions(row) {
	const fieldtype = fieldOf(row)?.fieldtype;
	return operatorsFor(fieldtype).map((operator) => ({
		label: operatorLabel(operator, fieldtype),
		value: operator,
	}));
}

function kindOf(row) {
	return valueKind(row.operator, fieldOf(row)?.fieldtype);
}

// The descriptor handed to ProfileFieldControl. The control must be enabled even
// when the underlying field is read-only on the form: filtering is not writing.
function valueField(row) {
	const field = fieldOf(row);
	if (!field) return { fieldname: "value", label: __("Value"), fieldtype: "Data" };
	return { ...field, label: __("Value"), reqd: 0, read_only: 0 };
}

function dateInputType(row) {
	return fieldOf(row)?.fieldtype === "Datetime" ? "datetime-local" : "date";
}

function setBound(row, index, value) {
	const next = Array.isArray(row.value) ? [...row.value] : [null, null];
	next[index] = value;
	row.value = next;
}

const checkOptions = () => [
	{ label: __("Yes"), value: "1" },
	{ label: __("No"), value: "0" },
];

// Changing the field can invalidate the operator (a Date has no "contains"), and
// the old value is meaningless against the new field either way. The fieldname is
// taken from the event rather than read back off the row, so this never depends
// on which handler the compiler happens to run first.
function onFieldChange(row, option) {
	const fieldname = option?.value ?? option;
	if (!fieldname) return;
	row.fieldname = fieldname;
	resetOperator(row);
}

function resetOperator(row) {
	const operators = operatorsFor(fieldOf(row)?.fieldtype);
	if (!operators.includes(row.operator)) row.operator = operators[0];
	onOperatorChange(row);
}

// "is between" carries a pair, everything else a scalar — switching operator has
// to switch the shape too, or the next value written lands in the wrong slot.
function onOperatorChange(row) {
	row.value = row.operator === "between" ? [null, null] : null;
}

async function addRow(option) {
	const fieldname = option?.value ?? option;
	const field = fieldname ? byName.value[fieldname] : props.fields[0];
	rows.value = [...rows.value, blankFilter(field)];
	await nextTick();
	// Land the caret in the row that was just added rather than at the top.
	rowEls.value[rows.value.length - 1]?.querySelector("button, select, input")?.focus();
}

async function removeRow(index) {
	rows.value = rows.value.filter((_, i) => i !== index);
	await nextTick();
	// The removed row took the focus with it; put it somewhere predictable.
	footerEl.value?.querySelector("button")?.focus();
}

function clearAll() {
	rows.value = [];
}
</script>

<template>
	<Popover placement="bottom-start">
		<template #target="{ togglePopover }">
			<div class="flex items-center">
				<Button
					variant="subtle"
					:class="count ? 'rounded-r-none' : ''"
					@click="togglePopover"
				>
					<template #prefix><ListFilterIcon class="h-4 w-4" /></template>
					{{ __("Filters") }}
					<template v-if="count" #suffix>
						<span
							class="flex h-4 min-w-4 items-center justify-center rounded bg-white px-1 text-xs font-medium tabular-nums text-ink-gray-8"
						>
							{{ count }}
						</span>
					</template>
				</Button>
				<Button
					v-if="count"
					variant="subtle"
					class="rounded-l-none border-l border-outline-gray-3"
					:aria-label="__('Clear all filters')"
					@click.stop="clearAll"
				>
					<template #icon><X class="h-4 w-4" /></template>
				</Button>
			</div>
		</template>

		<template #body>
			<div
				role="group"
				:aria-label="__('Filters')"
				class="my-2 max-h-[70vh] min-w-80 overflow-y-auto rounded-lg border border-outline-gray-2 bg-white p-3 shadow-xl sm:min-w-[34rem]"
			>
				<p v-if="loading && !fields.length" class="py-2 text-sm text-ink-gray-5">
					{{ __("Loading…") }}
				</p>

				<template v-else>
					<p v-if="!rows.length" class="pb-3 text-sm text-ink-gray-5">
						{{ __("No filter yet. Pick a field to narrow this list.") }}
					</p>

					<ul v-else class="space-y-3">
						<li
							v-for="(row, index) in rows"
							:key="index"
							:ref="(el) => (rowEls[index] = el)"
							role="group"
							:aria-label="index === 0 ? __('First condition') : __('And condition')"
							class="flex flex-wrap items-end gap-2"
						>
							<span class="pb-1.5 text-xs uppercase tracking-wide text-ink-gray-5">
								{{ index === 0 ? __("Where") : __("And") }}
							</span>

							<div class="w-44">
								<Autocomplete
									:model-value="row.fieldname"
									:options="fieldOptions"
									:label="__('Field')"
									:placeholder="__('Choose a field')"
									@change="(option) => onFieldChange(row, option)"
								/>
							</div>

							<FormControl
								v-model="row.operator"
								type="select"
								:label="__('Condition')"
								:options="operatorOptions(row)"
								class="w-40"
								@update:model-value="() => onOperatorChange(row)"
							/>

							<div v-if="kindOf(row) === 'range'" class="flex gap-2">
								<FormControl
									:type="dateInputType(row)"
									:label="__('From')"
									:model-value="row.value?.[0]"
									class="w-36"
									@update:model-value="(v) => setBound(row, 0, v)"
								/>
								<FormControl
									:type="dateInputType(row)"
									:label="__('To')"
									:model-value="row.value?.[1]"
									class="w-36"
									@update:model-value="(v) => setBound(row, 1, v)"
								/>
							</div>
							<FormControl
								v-else-if="kindOf(row) === 'timespan'"
								v-model="row.value"
								type="select"
								:label="__('Period')"
								:options="timespanOptions()"
								class="w-44"
							/>
							<FormControl
								v-else-if="kindOf(row) === 'check'"
								v-model="row.value"
								type="select"
								:label="__('Value')"
								:options="checkOptions()"
								class="w-44"
							/>
							<FormControl
								v-else-if="kindOf(row) === 'text'"
								v-model="row.value"
								type="text"
								:label="__('Value')"
								class="w-44"
							/>
							<div v-else-if="kindOf(row) === 'field'" class="w-44">
								<ProfileFieldControl
									v-model="row.value"
									:field="valueField(row)"
								/>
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

					<div ref="footerEl" class="flex items-center justify-between gap-2 pt-3">
						<Autocomplete
							:model-value="null"
							:options="unusedFieldOptions"
							:placeholder="__('Choose a field')"
							@change="addRow"
						>
							<template #target="{ togglePopover }">
								<Button
									variant="ghost"
									:disabled="!fields.length"
									@click="togglePopover()"
								>
									<template #prefix><Plus class="h-4 w-4" /></template>
									{{ __("Add filter") }}
								</Button>
							</template>
						</Autocomplete>

						<Button v-if="rows.length" variant="ghost" @click="clearAll">
							{{ __("Clear all") }}
						</Button>
					</div>
				</template>
			</div>
		</template>
	</Popover>
</template>
