<script setup>
// Manager shift-planning roster, ported from the standalone /hr/roster SPA into
// /dokosrh. HR-only (guarded by the router meta.requiresHR). Reuses all
// hrms.api.roster.* endpoints unchanged.
import MonthView from "@/components/roster/MonthView.vue";
</script>

<template>
	<BPage>
		<BHeader :title="__('Roster')" />
		<MonthView />
	</BPage>
</template>
