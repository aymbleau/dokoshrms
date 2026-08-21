<script setup>
// Renders a single settings field from a server field descriptor
// ({ fieldname, label, fieldtype, options, reqd, read_only, value }), mapping
// the Frappe fieldtype to a frappe-ui FormControl (or a dokos-ui BFrappeLink for
// Link fields). Two-way bound via v-model.
import { computed } from "vue";
import { FormControl } from "frappe-ui";
import { BFrappeLink } from "dokos-ui";

const props = defineProps({
        field: { type: Object, required: true },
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
</script>

<template>
        <BFrappeLink
                v-if="field.fieldtype === 'Link'"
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
</template>