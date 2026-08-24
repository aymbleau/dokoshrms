<script setup>
// Renders a single settings field from a server field descriptor
// ({ fieldname, label, fieldtype, options, reqd, read_only, value }), mapping
// the Frappe fieldtype to a frappe-ui FormControl (or a dokos-ui BFrappeLink for
// Link fields). Link fields given a `filters` prop render as a BAutocomplete
// instead, because BFrappeLink cannot keep filters across its searches.
// Two-way bound via v-model.
import { computed, onMounted } from "vue";
import { FormControl, createResource, debounce } from "frappe-ui";
import { BAutocomplete, BFrappeLink } from "dokos-ui";

const props = defineProps({
        field: { type: Object, required: true },
        filters: { type: Object, default: null },
        description: { type: String, default: "" },
});
const model = defineModel();

// frappe-ui FormControl "type" for the simple (non-Link) field types.
const controlType = computed(() => {
        switch (props.field.fieldtype) {
                case "Small Text":
                case "Text":
                case "Long Text":
                        return "textarea";
                case "Select":
                        return "select";
                case "Check":
                        return "checkbox";
                case "Int":
                case "Float":
                case "Currency":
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

// Frappe stores Select choices as a newline-separated string. A blank leading
// option lets optional selects be cleared.
const selectOptions = computed(() => {
        const raw = props.field.options || "";
        const opts = raw
                .split("\n")
                .map((o) => o.trim())
                .filter((o) => o.length)
                .map((o) => ({ label: __(o), value: o }));
        return props.field.reqd ? opts : [{ label: "", value: "" }, ...opts];
});

// BFrappeLink drops its `filters` prop on every reload (mount and keystrokes),
// so a filtered Link field would leak excluded records back into the
// suggestions. When filters are provided, drive a BAutocomplete ourselves and
// keep the filters on every search.
const filteredOptions = createResource({
        url: "frappe.desk.search_link",
        method: "POST",
        makeParams: (params) => ({
                doctype: props.field.options,
                txt: params?.txt || "",
                filters: props.filters || {},
        }),
        transform: (data) =>
                data.map((doc) => {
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

const searchFilteredOptions = debounce(
        (txt) => filteredOptions.submit({ txt: txt ?? "" }),
        300,
);

onMounted(() => {
        if (props.field.fieldtype === "Link" && props.filters) {
                filteredOptions.submit({ txt: "" });
        }
});
</script>

<template>
        <div>
                <BAutocomplete
                        v-if="field.fieldtype === 'Link' && filters"
                        v-model="model"
                        :options="filteredOptions.data || []"
                        :placeholder="field.label"
                        :disabled="!!field.read_only"
                        @update:query="searchFilteredOptions"
                />
                <BFrappeLink
                        v-else-if="field.fieldtype === 'Link'"
                        v-model="model"
                        :doctype="field.options"
                        :label="field.label"
                        :disabled="!!field.read_only"
                />
                <FormControl
                        v-else
                        v-model="model"
                        :type="controlType"
                        :label="field.label"
                        :options="field.fieldtype === 'Select' ? selectOptions : undefined"
                        :disabled="!!field.read_only"
                        :required="!!field.reqd"
                        :min="field.fieldtype === 'Rating' ? 1 : undefined"
                        :max="field.fieldtype === 'Rating' ? 5 : undefined"
                />
                <p v-if="description" class="mt-1 text-xs text-ink-gray-5">{{ description }}</p>
        </div>
</template>