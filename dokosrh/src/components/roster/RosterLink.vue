<template>
	<div>
		<span class="block text-xs leading-5 text-ink-gray-6">
			{{ props.label }}
		</span>
		<Combobox
			size="sm"
			v-model="value"
			:options="displayOptions"
			:filterable="false"
			:class="disabled ? 'pointer-events-none' : ''"
			:disabled="disabled"
			@update:query="handleQueryUpdate"
		/>
	</div>
</template>

<script setup>
import { createResource, Combobox, debounce } from "frappe-ui";
import { ref, computed, watch, onMounted } from "vue";

const props = defineProps({
	doctype: {
		type: String,
		required: true,
	},
	modelValue: {
		type: String,
		required: false,
		default: "",
	},
	filters: {
		type: Object,
		default: () => ({}),
	},
	disabled: {
		type: Boolean,
		default: false,
	},
	label: {
		type: String,
		default: "",
	},
});

const emit = defineEmits(["update:modelValue"]);

const searchText = ref("");
const selectedOption = ref(null);
const displayOptions = computed(() => {
	const results = options.data || [];
	if (!props.modelValue || results.some((option) => option.value === props.modelValue)) {
		return results;
	}
	return selectedOption.value?.value === props.modelValue
		? [selectedOption.value, ...results]
		: results;
});

const value = computed({
	get: () => props.modelValue,
	set: (val) => {
		if (typeof val === "string") {
			emit("update:modelValue", val);
		} else {
			emit("update:modelValue", val?.value || "");
		}
	},
});

const options = createResource({
	url: "frappe.desk.search.search_link",
	params: {
		doctype: props.doctype,
		txt: searchText.value,
		filters: props.filters,
	},
	method: "POST",
	transform: (data) => {
		return data.map((doc) => {
			let title = null;
			if (doc.label && doc.label !== doc.value) {
				title = doc.label;
			} else if (doc.description) {
				title = doc.description.split(",")[0];
			}
			return {
				label: title ? `${title} : ${doc.value}` : doc.value,
				value: doc.value,
			};
		});
	},
});

watch(
	() => [props.modelValue, options.data],
	([modelValue, results]) => {
		if (!modelValue) {
			selectedOption.value = null;
			return;
		}
		const selected = (results || []).find((option) => option.value === modelValue);
		if (selected) selectedOption.value = selected;
	},
	{ immediate: true },
);

const reloadOptions = (searchTextVal) => {
	options.update({
		params: {
			txt: searchTextVal,
			doctype: props.doctype,
			filters: props.filters,
		},
	});
	options.reload();
};

const handleQueryUpdate = debounce((newQuery) => {
	const val = newQuery || "";
	if (searchText.value === val) return;
	searchText.value = val;
	reloadOptions(val);
}, 300);

onMounted(() => {
	reloadOptions(props.modelValue || "");
});

watch(
	() => props.doctype,
	() => {
		if (!props.doctype || props.doctype === options.doctype) return;
		reloadOptions("");
	},
);

watch(
	() => props.filters,
	() => reloadOptions(""),
);
</script>
