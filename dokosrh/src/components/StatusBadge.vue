<script setup>
// Maps an HRMS document status to a dokos-ui BBadge theme. Falls back to gray.
import { computed } from "vue";
import { BBadge } from "dokos-ui";

const props = defineProps({
	status: { type: String, default: "" },
});

const THEME = {
	// approved / positive
	Approved: "green",
	Submitted: "green",
	Active: "green",
	Present: "green",
	Paid: "green",
	// pending / neutral-warning
	Open: "orange",
	Draft: "orange",
	"Pending Approval": "orange",
	"On Leave": "orange",
	Inactive: "gray",
	// negative
	Rejected: "red",
	Cancelled: "red",
	Absent: "red",
};

const theme = computed(() => THEME[props.status] || "gray");
</script>

<template>
	<BBadge v-if="status" :theme="theme" variant="subtle">{{ __(status) }}</BBadge>
</template>
