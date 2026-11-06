<script setup>
// Employee and team planning, hosted on /dokosrh/planning.
//
// This is the exact same month view as the HR Roster (/dokosrh/roster), so shifts,
// holidays, approved leaves and pending leave requests are rendered by the same
// components (MonthView -> MonthViewTable) and stay in sync with the HR screen.
// Planning-specific endpoints limit regular employees to their own record,
// Managers to their reports_to subtree, and HR users to the full roster.
// Ordinary employees get a read-only view; manager and HR actions keep their
// existing backend permission checks.
import MonthView from "@/components/roster/MonthView.vue";
</script>

<template>
	<BPage>
		<BHeader :title="__('Planning')" />
		<MonthView manager-planning />
	</BPage>
</template>
