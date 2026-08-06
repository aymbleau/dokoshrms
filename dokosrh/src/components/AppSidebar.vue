<script setup>
// Dokos RH sidebar navigation (dokos-ui BLayout side slot).
// Role-aware: every employee sees self-service links; HR roles additionally see
// the admin/approval surfaces.
import { BSidebarLink, BSidebarBrand } from "dokos-ui";
import { session } from "@/data/session";
import { useUserMenu } from "@/data/userMenu";
import AppSidebarGroup from "@/components/AppSidebarGroup.vue";

// Served by Frappe at runtime from hrms/public/images; kept as a runtime string
// so Vite doesn't try to resolve it as a bundled asset at build time.
const logoUrl = "/assets/hrms/images/dokos-hr-logo.svg";

const { options } = useUserMenu();
</script>

<template>
	<!-- Brand: logo + current user, opening the user menu (desktop only; the
	mobile sidebar collapses to a bottom tab bar, where the menu lives on the
	topbar avatar instead). -->
	<BSidebarBrand :title="session.user?.full_name" :options="options">
		<template #logo><img :src="logoUrl" alt="" class="h-7" /></template>
		{{ session.user?.full_name }}
	</BSidebarBrand>

	<!-- Labels collapse to icons-only on mobile (the bottom tab bar); kept in the
	a11y tree via sr-only so screen readers still announce each destination. -->
	<BSidebarLink :to="{ name: 'Home' }" icon="lucide-home">
		<span class="max-md:sr-only">{{ __("Home") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyLeave' }" icon="lucide-calendar">
		<span class="max-md:sr-only">{{ __("Leave") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyAttendance' }" icon="lucide-clock">
		<span class="max-md:sr-only">{{ __("Attendance") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyExpenses' }" icon="lucide-credit-card">
		<span class="max-md:sr-only">{{ __("Expenses") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyDocuments' }" icon="lucide-folder-lock">
		<span class="max-md:sr-only">{{ __("Documents") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'MyRequests' }" icon="lucide-life-buoy">
		<span class="max-md:sr-only">{{ __("HR Requests") }}</span>
	</BSidebarLink>
	<BSidebarLink :to="{ name: 'Directory' }" icon="lucide-users">
		<span class="max-md:sr-only">{{ __("Directory") }}</span>
	</BSidebarLink>

	<!-- HR / manager surfaces -->
	<template v-if="session.isHR">
		<hr class="max-md:hidden" />
		<BSidebarLink :to="{ name: 'Approvals' }" icon="lucide-check-square">
			<span class="max-md:sr-only">{{ __("Approvals") }}</span>
		</BSidebarLink>
		<BSidebarLink :to="{ name: 'Roster' }" icon="lucide-layout-grid">
			<span class="max-md:sr-only">{{ __("Roster") }}</span>
		</BSidebarLink>

		<!-- HR workspace areas (collapsible). Desktop-only: deep admin lives on the
		full layout, not the mobile bottom tab bar. -->
		<div class="max-md:hidden">
			<hr />
			<AppSidebarGroup :label="__('People')" icon="lucide-users" storage-key="people" route-prefix="/people">
				<BSidebarLink :to="{ name: 'People', params: { tab: 'employees' } }">
					{{ __("Employees") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'People', params: { tab: 'departments' } }">
					{{ __("Departments") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'People', params: { tab: 'designations' } }">
					{{ __("Designations") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Recruitment')" icon="lucide-users" storage-key="recruitment"
				route-prefix="/recruitment">
				<BSidebarLink :to="{ name: 'Recruitment' }">
					{{ __("Dashboard") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Recruitment', params: { tab: 'openings' } }">
					{{ __("Job Openings") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Recruitment', params: { tab: 'applicants' } }">
					{{ __("Applicants") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Recruitment', params: { tab: 'interviews' } }">
					{{ __("Interviews") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Recruitment', params: { tab: 'offers' } }">
					{{ __("Job Offers") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Leaves')" icon="lucide-calendar" storage-key="leaves" route-prefix="/leaves">
				<BSidebarLink :to="{ name: 'Leaves', params: { tab: 'applications' } }">
					{{ __("Applications") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Leaves', params: { tab: 'allocations' } }">
					{{ __("Allocations") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Leaves', params: { tab: 'encashments' } }">
					{{ __("Encashments") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Leaves', params: { tab: 'holidays' } }">
					{{ __("Holiday Lists") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Shift & Attendance')" icon="lucide-clock" storage-key="attendance-admin"
				route-prefix="/attendance-admin">
				<BSidebarLink :to="{ name: 'ShiftAttendance', params: { tab: 'attendance' } }">
					{{ __("Attendance") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ShiftAttendance', params: { tab: 'shift-assignments' } }">
					{{ __("Shift Assignments") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ShiftAttendance', params: { tab: 'timesheets' } }">
					{{ __("Timesheets") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ShiftAttendance', params: { tab: 'overtime' } }">
					{{ __("Overtime") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Expenses')" icon="lucide-credit-card" storage-key="expenses-admin"
				route-prefix="/expenses-admin">
				<BSidebarLink :to="{ name: 'ExpensesAdmin', params: { tab: 'claims' } }">
					{{ __("Expense Claims") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ExpensesAdmin', params: { tab: 'advances' } }">
					{{ __("Advances") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ExpensesAdmin', params: { tab: 'travel' } }">
					{{ __("Travel Requests") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'ExpensesAdmin', params: { tab: 'vehicle-logs' } }">
					{{ __("Vehicle Logs") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Lifecycle')" icon="lucide-user-check" storage-key="lifecycle"
				route-prefix="/lifecycle">

				<BSidebarLink :to="{ name: 'Lifecycle' }">
					{{ __("Dashboard") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Lifecycle', params: { tab: 'onboarding' } }">
					{{ __("Onboarding") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Lifecycle', params: { tab: 'separations' } }">
					{{ __("Separations") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Lifecycle', params: { tab: 'grievances' } }">
					{{ __("Grievances") }}
				</BSidebarLink>

				<BSidebarLink :to="{ name: 'Lifecycle', params: { tab: 'training-events' } }">
					{{ __("Training Events") }}
				</BSidebarLink>

			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Performance')" icon="lucide-star" storage-key="performance"
				route-prefix="/performance">
				<BSidebarLink :to="{ name: 'Performance', params: { tab: 'appraisals' } }">
					{{ __("Appraisals") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Performance', params: { tab: 'goals' } }">
					{{ __("Goals") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Performance', params: { tab: 'feedback' } }">
					{{ __("Feedback") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Skills')" icon="lucide-target" storage-key="skills" route-prefix="/skills">
				<BSidebarLink :to="{ name: 'Skills', params: { tab: 'job-profiles' } }">
					{{ __("Job Profiles") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Skills', params: { tab: 'skill-maps' } }">
					{{ __("Skill Maps") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Skills', params: { tab: 'gap' } }">
					{{ __("Skill Gap") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Analytics')" icon="lucide-bar-chart-3" storage-key="analytics"
				route-prefix="/analytics">
				<BSidebarLink :to="{ name: 'Analytics', params: { tab: 'headcount' } }">
					{{ __("Headcount") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Analytics', params: { tab: 'reports' } }">
					{{ __("Reports") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Training')" icon="lucide-graduation-cap" storage-key="training"
				route-prefix="/training">
				<BSidebarLink :to="{ name: 'Training', params: { tab: 'requests' } }">
					{{ __("Needs") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Training', params: { tab: 'plans' } }">
					{{ __("Plan & Budget") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Training', params: { tab: 'events' } }">
					{{ __("Sessions") }}
				</BSidebarLink>
			</AppSidebarGroup>
			<AppSidebarGroup :label="__('Career & Succession')" icon="lucide-trending-up" storage-key="talent"
				route-prefix="/talent">
				<BSidebarLink :to="{ name: 'Talent', params: { tab: 'succession' } }">
					{{ __("Succession Plans") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Talent', params: { tab: 'nine-box' } }">
					{{ __("Nine-Box Grid") }}
				</BSidebarLink>
				<BSidebarLink :to="{ name: 'Talent', params: { tab: 'pools' } }">
					{{ __("Talent Pools") }}
				</BSidebarLink>
			</AppSidebarGroup>
		</div>
	</template>
</template>
