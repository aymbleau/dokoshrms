<script setup>
// Manager shift-planning roster, ported from the standalone /hr/roster SPA into
// /dokosrh. HR-only (guarded by the router meta.requiresHR). Reuses all
// hrms.api.roster.* endpoints unchanged.
import MonthView from "@/components/roster/MonthView.vue";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
</script>

<template>
	<BPage>
		<BHeader :title="__('Roster')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'HR' }" />
					<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Roster') }]" />
				</div>
			</template>
		</BHeader>
		<MonthView />
	</BPage>
</template>
