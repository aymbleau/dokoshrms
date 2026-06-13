<script setup>
// Dokos RH sidebar navigation (dokos-ui BLayout side slot).
// Role-aware: every employee sees self-service links; HR roles additionally see
// the admin/approval surfaces.
import { BSidebarLink } from "dokos-ui";
import { session } from "@/data/session";
</script>

<template>
	<!-- Labels collapse to icons-only on mobile (the bottom tab bar); kept in the
	a11y tree via sr-only so screen readers still announce each destination. -->
	<BSidebarLink :to="{ name: 'Home' }" icon="home">
		<span class="max-md:sr-only">{{ __("Home") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyLeave' }" icon="calendar">
		<span class="max-md:sr-only">{{ __("Leave") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyAttendance' }" icon="clock">
		<span class="max-md:sr-only">{{ __("Attendance") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyExpenses' }" icon="credit-card">
		<span class="max-md:sr-only">{{ __("Expenses") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'Directory' }" icon="users">
		<span class="max-md:sr-only">{{ __("Directory") }}</span>
	</BSidebarLink>

	<!-- HR / manager surfaces -->
	<template v-if="session.isHR">
		<hr class="max-md:hidden" />
		<BSidebarLink :to="{ name: 'Approvals' }" icon="check-square">
			<span class="max-md:sr-only">{{ __("Approvals") }}</span>
		</BSidebarLink>
		<BSidebarLink :to="{ name: 'Roster' }" icon="grid">
			<span class="max-md:sr-only">{{ __("Roster") }}</span>
		</BSidebarLink>
	</template>

	<div class="max-md:hidden flex-1 grow" />
	<hr class="max-md:hidden" />
	<BSidebarLink :to="{ name: 'MyProfile' }" icon="user">
		<span class="max-md:sr-only">{{ __("My Profile") }}</span>
	</BSidebarLink>
	<BSidebarLink as="a" href="/app/home" target="" icon="external-link">
		<span class="max-md:sr-only">{{ __("Open Desk") }}</span>
	</BSidebarLink>
</template>
