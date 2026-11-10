<script setup>
// Read rendering of one field on a record page, from a server field descriptor
// ({ fieldname, label, fieldtype, options, value, precision, … }).
//
// The counterpart of ProfileFieldControl, which handles the EDIT side. This one
// exists because a page must display fieldtypes the edit control has no renderer
// for (Rating, Attach, Text Editor, Duration, …) — those come back from the server
// flagged `editable: false`.
import { computed } from "vue";
import DOMPurify from "dompurify";
import { Check, Minus, Paperclip, Star } from "lucide-vue-next";
import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute, hasDetailPage } from "@/utils/recordRoute";
import { formatAmount, formatDate, formatNumber } from "@/utils/format";

const props = defineProps({
	field: { type: Object, required: true },
	// The whole record, for values a field cannot format alone (currency code).
	record: { type: Object, default: () => ({}) },
	// Render this field as a status pill rather than plain text.
	asStatus: { type: Boolean, default: false },
});

const value = computed(() => props.field.value);

const isEmpty = computed(
	() => value.value === null || value.value === undefined || value.value === "",
);

const linkTo = computed(() => {
	if (props.field.fieldtype !== "Link" || !props.field.options || isEmpty.value) return null;
	return hasDetailPage(props.field.options)
		? detailRoute(props.field.options, value.value)
		: null;
});

// Frappe's Rating persists a fraction of the scale (stars / options), not a count.
const RATING_SCALE = 5;
const ratingStars = computed(() => Math.round(Number(value.value || 0) * RATING_SCALE));

const durationText = computed(() => {
	const total = Number(value.value || 0);
	const hours = Math.floor(total / 3600);
	const minutes = Math.floor((total % 3600) / 60);
	return `${hours}h ${String(minutes).padStart(2, "0")}m`;
});

// Rich text is the one value rendered as MARKUP, so it is sanitised here rather
// than trusted. Frappe does sanitise on write (BaseDocument._sanitize_content),
// but that runs inside validate() and is skipped for fields flagged
// `ignore_xss_filter`, for docs written through db_set / frappe.db.set_value, and
// for rows imported or migrated straight into the table. Any of those reaches the
// SPA as stored HTML with the user's full session behind it.
function decodeEncodedMarkup(value) {
	let html = String(value ?? "");
	// Some legacy/imported rich-text values contain escaped tags (`&lt;p&gt;`)
	// instead of markup. Decode only when an encoded tag is present, then let
	// DOMPurify sanitize the result before it reaches v-html.
	for (let pass = 0; pass < 2 && /&lt;\/?[a-z][^&]*?&gt;/i.test(html); pass++) {
		const textarea = document.createElement("textarea");
		textarea.innerHTML = html;
		const decoded = textarea.value;
		if (decoded === html) break;
		html = decoded;
	}
	return html;
}

const safeHtml = computed(() =>
	DOMPurify.sanitize(decodeEncodedMarkup(value.value)),
);

const text = computed(() => {
	const raw = value.value;
	switch (props.field.fieldtype) {
		case "Currency":
			return formatAmount(raw, props.record.currency);
		case "Percent":
			return `${formatNumber(raw, 1)} %`;
		case "Float":
			return formatNumber(raw, props.field.precision || 2);
		case "Int":
			return formatNumber(raw, 0);
		case "Date":
		case "Datetime":
			return formatDate(raw);
		case "Select":
			return __(String(raw));
		default:
			return String(raw);
	}
});
</script>

<template>
	<span v-if="isEmpty" class="text-ink-gray-4" aria-label="—">—</span>

	<StatusBadge v-else-if="asStatus" :status="String(value)" />

	<router-link
		v-else-if="linkTo"
		:to="linkTo"
		class="text-ink-gray-9 underline decoration-ink-gray-5 underline-offset-2 hover:decoration-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
	>
		{{ value }}
	</router-link>

	<!-- Check: an icon alone would carry meaning by shape only, so label it. -->
	<span v-else-if="field.fieldtype === 'Check'" class="inline-flex items-center gap-1">
		<Check v-if="value" class="h-4 w-4 text-ink-green-3" aria-hidden="true" />
		<Minus v-else class="h-4 w-4 text-ink-gray-4" aria-hidden="true" />
		<span class="sr-only">{{ value ? __("Yes") : __("No") }}</span>
	</span>

	<span
		v-else-if="field.fieldtype === 'Rating'"
		class="inline-flex items-center gap-0.5"
		role="img"
		:aria-label="__('{0} out of {1}', [ratingStars, 5])"
	>
		<Star
			v-for="n in 5"
			:key="n"
			class="h-3.5 w-3.5"
			:class="n <= ratingStars ? 'fill-amber-400 text-amber-400' : 'text-ink-gray-3'"
			aria-hidden="true"
		/>
	</span>

	<a
		v-else-if="field.fieldtype === 'Attach' || field.fieldtype === 'Attach Image'"
		:href="String(value)"
		target="_blank"
		rel="noopener"
		class="inline-flex items-center gap-1 text-ink-gray-9 underline decoration-ink-gray-5 underline-offset-2 hover:decoration-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
	>
		<Paperclip class="h-3.5 w-3.5" aria-hidden="true" />
		{{ __("Open") }}
	</a>

	<span v-else-if="field.fieldtype === 'Color'" class="inline-flex items-center gap-1.5">
		<span
			class="inline-block h-3 w-3 rounded-full ring-1 ring-outline-gray-3"
			:style="{ backgroundColor: String(value) }"
			aria-hidden="true"
		/>
		{{ value }}
	</span>

	<span v-else-if="field.fieldtype === 'Duration'">{{ durationText }}</span>

	<!-- eslint-disable-next-line vue/no-v-html -- sanitised above, see safeHtml. -->
	<div
		v-else-if="['Text Editor', 'Markdown Editor', 'HTML Editor'].includes(field.fieldtype)"
		class="prose prose-sm max-w-none text-ink-gray-8"
		v-html="safeHtml"
	/>

	<span
		v-else-if="['Small Text', 'Text', 'Long Text', 'Code'].includes(field.fieldtype)"
		class="whitespace-pre-line"
	>
		{{ value }}
	</span>

	<span v-else>{{ text }}</span>
</template>
