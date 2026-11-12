<script setup>
// Renders a single settings field from a server field descriptor
// ({ fieldname, label, fieldtype, options, reqd, read_only, value, display_only }), mapping
// the Frappe fieldtype to a frappe-ui FormControl or a dokos-ui BAutocomplete
// for searchable Link fields.
// Two-way bound via v-model.
import { computed, onMounted, ref, watch } from "vue";
import { FormControl, createResource, debounce } from "frappe-ui";

const props = defineProps({
	field: { type: Object, required: true },
	filters: { type: Object, default: null },
	searchMethod: { type: String, default: "frappe.desk.search.search_link" },
	trigger: { type: String, default: "input" },
	description: { type: String, default: "" },
	hideLabel: { type: Boolean, default: false },
	hideLabelOnDesktop: { type: Boolean, default: false },
});
const model = defineModel();
const filterKey = computed(() => JSON.stringify(props.filters || {}));
const selectedLinkOption = ref(null);
const linkQuery = ref("");
const linkOpen = ref(false);
const companyNotSelected = computed(
	() =>
		!!props.filters &&
		Object.prototype.hasOwnProperty.call(props.filters, "company") &&
		!props.filters.company,
);

const isDisplayOnly = computed(() => !!props.field.display_only);

// frappe-ui FormControl "type" for the simple (non-Link) field types.
const controlType = computed(() => {
	switch (props.field.fieldtype) {
		case "Small Text":
		case "Text":
		case "Long Text":
		case "Text Editor":
			return "textarea";
		case "Select":
			return "select";
		case "Check":
			return "checkbox";
		case "Int":
		case "Float":
		case "Currency":
		case "Percent":
		case "Rating":
			return "number";
		case "Date":
			return "date";
		case "Datetime":
			return "datetime-local";
		case "Time":
			return "time";
		default:
			return "text";
	}
});

// A native datetime-local input is directly editable inside modal dialogs.
// Keep Frappe's `YYYY-MM-DD HH:mm:ss` value format at the form boundary.
const controlValue = computed({
	get() {
		if (props.field.fieldtype !== "Datetime" || !model.value) return model.value;
		return String(model.value).replace(" ", "T").slice(0, 16);
	},
	set(value) {
		if (props.field.fieldtype !== "Datetime" || !value) {
			model.value = value;
			return;
		}
		model.value = `${String(value).replace("T", " ")}:00`;
	},
});

// Frappe stores Select choices as a newline-separated string. A blank leading
// option lets optional selects be cleared.
const selectOptions = computed(() => {
	const raw = props.field.options || "";
	const opts = raw
		.split("\n")
		.map((o) => o.trim())
		.filter((o) => o.length)
		.map((o) => ({ label: __(o), value: o }));
	return props.field.reqd
		? opts
		: [{ label: props.field.filterPlaceholder || "", value: "" }, ...opts];
});

// BFrappeLink drops its `filters` prop on every reload (mount and keystrokes),
// so a filtered Link field would leak excluded records back into the
// suggestions. When filters are provided, drive a BAutocomplete ourselves and
// keep the filters on every search.
const filteredOptions = createResource({
	url: props.searchMethod,
	method: "POST",
	makeParams: (params) => ({
		doctype: props.field.options,
		txt: params?.txt || "",
		filters: props.filters || {},
		page_length: 50,
	}),
	transform: (data) =>
		(data || []).map((doc) => {
			const title = doc?.description?.split(",")?.[0]?.trim();
			return {
				label:
					title && title !== doc.value
						? `${title} (${doc.value})`
						: doc.value,
				value: doc.value,
			};
		}),
});

const linkOptions = computed(() => {
	const options = filteredOptions.data || [];
	if (
		selectedLinkOption.value &&
		!options.some((option) => option.value === selectedLinkOption.value.value)
	) {
		return [selectedLinkOption.value, ...options];
	}
	return options;
});

const searchFilteredOptions = debounce(
	(txt) => filteredOptions.submit({ txt: txt ?? "" }),
	300,
);

function loadFilteredOptions(txt = model.value || "") {
	filteredOptions.submit({ txt });
}

function onLinkQueryUpdate(txt) {
	if (props.trigger === "button" && linkOpen.value && !txt) {
		loadFilteredOptions("");
		return;
	}
	searchFilteredOptions(txt);
}

onMounted(() => {
	if (props.field.fieldtype === "Link") {
		loadFilteredOptions();
	}
});

watch(filterKey, () => {
	if (props.field.fieldtype === "Link") {
		loadFilteredOptions();
	}
});

watch(linkOpen, (isOpen) => {
	if (!isOpen) return;
	// Reopening the selector should show the available records again rather
	// than keeping the previous search (or only the selected result) in view.
	if (linkQuery.value) linkQuery.value = "";
	loadFilteredOptions("");
});

watch(
	() => model.value,
	(value, previous) => {
		if (
			!previous &&
			value &&
			props.field.fieldtype === "Link" &&
			props.filters
		) {
			loadFilteredOptions(value);
		}
	},
);

watch(
	() => [model.value, filteredOptions.data],
	([value, options]) => {
		if (!value || props.field.fieldtype !== "Link") {
			if (!value) selectedLinkOption.value = null;
			return;
		}
		const option = (options || []).find((item) => item.value === value);
		if (option) selectedLinkOption.value = option;
	},
	{ immediate: true },
);
</script>

<template>
	<div>
		<!-- Display-only fields: simple label/value display, no interactive control -->
		<div v-if="isDisplayOnly" class="flex items-start gap-2 text-sm">
			<span class="text-xs text-ink-gray-5 shrink-0 min-w-[140px]">{{ field.label }}</span>
			<span class="font-medium text-ink-gray-9 truncate">
				{{ field.value === null || field.value === undefined || field.value === '' ? '—' : field.value }}
			</span>
		</div>
		<!-- Link fields render as outlined selectors, including on blank child rows. -->
		<div v-else-if="field.fieldtype === 'Link'" class="min-w-0">
			<label
				class="mb-1 block text-xs font-medium text-ink-gray-6"
				:class="{ 'sm:hidden': hideLabelOnDesktop }"
			>
				{{ field.label }}
			</label>
			<FormControl
				v-model="model"
				v-model:query="linkQuery"
				v-model:open="linkOpen"
				type="combobox"
				:trigger="trigger"
				:options="linkOptions"
				:placeholder="
					companyNotSelected
						? __('Choose a company first')
						: __('Search for {0}', [field.label || ''])
				"
				:disabled="!!field.read_only || companyNotSelected"
				:filterable="false"
				:loading="filteredOptions.loading"
				variant="outline"
				size="md"
				:aria-label="field.label"
				@update:query="onLinkQueryUpdate"
			/>
		</div>
		<!-- Standard form control for other field types -->
		<FormControl
			v-else
			v-model="controlValue"
			:type="controlType"
			:label="hideLabel ? undefined : field.label"
			:aria-label="hideLabel ? field.label : undefined"
			:placeholder="hideLabel ? field.label : undefined"
			:options="field.fieldtype === 'Select' ? selectOptions : undefined"
			:disabled="!!field.read_only"
			:required="!!field.reqd"
			:rows="field.fieldtype === 'Text Editor' || field.fieldtype === 'Long Text' ? 4 : 3"
			:min="field.fieldtype === 'Rating' ? 1 : field.fieldtype === 'Percent' ? 0 : undefined"
			:max="field.fieldtype === 'Rating' ? 5 : field.fieldtype === 'Percent' ? 100 : undefined"
			:step="field.fieldtype === 'Rating' ? 1 : field.fieldtype === 'Percent' ? 0.01 : undefined"
		/>
		<p v-if="description" class="mt-1 text-xs text-ink-gray-5">{{ description }}</p>
	</div>
</template>
