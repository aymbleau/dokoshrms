<script setup>
// An HRMS document status as a pill. The status → colour mapping itself lives in
// data/statusColors.js, shared with the calendars and grids so the same status
// never reads as two different things in two places.
import { computed } from "vue";
import { BBadge } from "dokos-ui";
import { statusTheme } from "@/data/statusColors";

const props = defineProps({
	status: { type: [String, Number], default: "" },
	// Optional: disambiguates statuses that mean different things per doctype.
	doctype: { type: String, default: "" },
});

// Per-doctype display labels. Checked first, falls back to the raw status
// (translated globally). Only add an entry when the global label actively
// misleads for that doctype — e.g. Expense Claim's Submitted means "awaiting
// validation", while the global "Validé" reads as settled everywhere else.
const STATUS_LABELS_BY_DOCTYPE = {
	"Expense Claim": { Submitted: "Awaiting validation" },
	Timesheet: { Payslip: "Submitted" },
	Appraisal: { 0: "Draft", 1: "Submitted", 2: "Cancelled" },
};

const label = computed(() => STATUS_LABELS_BY_DOCTYPE[props.doctype]?.[props.status] || props.status);
const theme = computed(() => statusTheme(label.value, props.doctype));
</script>

<template>
	<BBadge
		v-if="status !== '' && status !== null && status !== undefined"
		:theme="theme"
		variant="subtle"
	>
		{{ __(label) }}
	</BBadge>
</template>
