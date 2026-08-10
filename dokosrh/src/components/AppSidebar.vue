<script setup>
import { BSidebarLink, BSidebarBrand } from "dokos-ui";
import { session } from "@/data/session";
import { useUserMenu } from "@/data/userMenu";
import AppSidebarGroup from "@/components/AppSidebarGroup.vue";

const logoUrl = "/assets/hrms/images/dokos-hr-logo.svg";

const { options } = useUserMenu();
</script>

<template>
	<!-- ========================================================= -->
	<!-- BRAND                                                       -->
	<!-- ========================================================= -->

	<BSidebarBrand
		:title="session.user?.full_name"
		:options="options"
	>
		<template #logo>
			<img :src="logoUrl" alt="" class="h-7" />
		</template>

		{{ session.user?.full_name }}
	</BSidebarBrand>

	<!-- ========================================================= -->
	<!-- ACCUEIL                                                     -->
	<!-- ========================================================= -->

	<BSidebarLink :to="{ name: 'Home' }" icon="lucide-home">
		<span class="max-md:sr-only">
			{{ __("Home") }}
		</span>
	</BSidebarLink>

	<!-- ========================================================= -->
	<!-- MON ESPACE                                                  -->
	<!-- ========================================================= -->

	<AppSidebarGroup
		:label="__('My Space')"
		icon="lucide-user"
		storage-key="my-space"
		route-prefix="/leave"
	>
		<BSidebarLink :to="{ name: 'MyLeave' }">
			{{ __("My Leave") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'MyAttendance' }">
			{{ __("My Time") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'MyExpenses' }">
			{{ __("My Expenses") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'MyDocuments' }">
			{{ __("My Documents") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'MyRequests' }">
			{{ __("My HR Requests") }}
		</BSidebarLink>

		<!-- Placeholder until the Dokos ticket integration is implemented -->
		<BSidebarLink
			to="#"
			@click.prevent
		>
			<div class="flex items-center justify-between gap-2">
				<span>{{ __("My Grievances") }}</span>

				<span
					class="rounded-full bg-surface-gray-2 px-1.5 py-0.5 text-xs text-ink-gray-5"
				>
					{{ __("Soon") }}
				</span>
			</div>
		</BSidebarLink>
	</AppSidebarGroup>

	<!-- ========================================================= -->
	<!-- ÉQUIPE                                                      -->
	<!-- ========================================================= -->

	<AppSidebarGroup
		:label="__('Team')"
		icon="lucide-users"
		storage-key="team"
		route-prefix="/roster"
	>
		<BSidebarLink :to="{ name: 'Roster' }">
			{{ __("My Team") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'Roster' }">
			{{ __("Planning") }}
		</BSidebarLink>

		<BSidebarLink :to="{ name: 'Directory' }">
			{{ __("Directory") }}
		</BSidebarLink>
	</AppSidebarGroup>

	<!-- ========================================================= -->
	<!-- RH                                                            -->
	<!-- ========================================================= -->

	<template v-if="session.isHR">

		<!-- ======================================================= -->
		<!-- PERSONNEL                                                -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('People')"
			icon="lucide-users-round"
			storage-key="people"
			route-prefix="/people"
		>
			<BSidebarLink
				:to="{
					name: 'People',
					params: { tab: 'employees' },
				}"
			>
				{{ __("Employees") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'People',
					params: { tab: 'departments' },
				}"
			>
				{{ __("Departments") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'People',
					params: { tab: 'designations' },
				}"
			>
				{{ __("Functions") }}
			</BSidebarLink>

			<!-- Job Profiles = Fiches de postes -->
			<BSidebarLink
				:to="{
					name: 'Skills',
					params: { tab: 'job-profiles' },
				}"
			>
				{{ __("Job Profiles") }}
			</BSidebarLink>

			<!-- Employee documents -->
			<BSidebarLink
				:to="{
					name: 'People',
					params: { tab: 'documents' },
				}"
			>
				{{ __("Documents") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- RECRUTEMENT                                              -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Recruitment')"
			icon="lucide-user-plus"
			storage-key="recruitment"
			route-prefix="/recruitment"
		>
			<BSidebarLink :to="{ name: 'Recruitment' }">
				{{ __("Recruitment") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Recruitment',
					params: { tab: 'openings' },
				}"
			>
				{{ __("Job Openings") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Recruitment',
					params: { tab: 'applicants' },
				}"
			>
				{{ __("Applications") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Recruitment',
					params: { tab: 'interviews' },
				}"
			>
				{{ __("Interviews") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Recruitment',
					params: { tab: 'offers' },
				}"
			>
				{{ __("Job Offers") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- CYCLE DE VIE                                             -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Employee Lifecycle')"
			icon="lucide-refresh-cw"
			storage-key="lifecycle"
			route-prefix="/lifecycle"
		>
			<BSidebarLink :to="{ name: 'Lifecycle' }">
				{{ __("Lifecycle") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Lifecycle',
					params: { tab: 'onboarding' },
				}"
			>
				{{ __("Onboarding") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Lifecycle',
					params: { tab: 'separations' },
				}"
			>
				{{ __("Separations") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Lifecycle',
					params: { tab: 'grievances' },
				}"
			>
				{{ __("Grievances") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Lifecycle',
					params: { tab: 'training-events' },
				}"
			>
				{{ __("Training") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- TEMPS & ABSENCES                                         -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Time & Absence')"
			icon="lucide-clock"
			storage-key="time-absence"
			route-prefix="/attendance-admin"
		>
			<BSidebarLink
				:to="{
					name: 'Leaves',
					params: { tab: 'allocations' },
				}"
			>
				{{ __("Allocations") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ShiftAttendance',
					params: { tab: 'attendance' },
				}"
			>
				{{ __("Attendance") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ShiftAttendance',
					params: { tab: 'shift-assignments' },
				}"
			>
				{{ __("Shifts") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ShiftAttendance',
					params: { tab: 'timesheets' },
				}"
			>
				{{ __("Hours") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ShiftAttendance',
					params: { tab: 'overtime' },
				}"
			>
				{{ __("Overtime") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- NOTES DE FRAIS                                           -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Expenses')"
			icon="lucide-credit-card"
			storage-key="expenses"
			route-prefix="/expenses-admin"
		>
			<BSidebarLink
				:to="{
					name: 'ExpensesAdmin',
					params: { tab: 'claims' },
				}"
			>
				{{ __("Expense Claims") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ExpensesAdmin',
					params: { tab: 'advances' },
				}"
			>
				{{ __("Advances") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ExpensesAdmin',
					params: { tab: 'travel' },
				}"
			>
				{{ __("Travel") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'ExpensesAdmin',
					params: { tab: 'vehicle-logs' },
				}"
			>
				{{ __("Vehicles") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- DÉVELOPPEMENT                                            -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Development')"
			icon="lucide-trending-up"
			storage-key="development"
			route-prefix="/performance"
		>
			<BSidebarLink
				:to="{
					name: 'Performance',
					params: { tab: 'appraisals' },
				}"
			>
				{{ __("Appraisals") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Performance',
					params: { tab: 'goals' },
				}"
			>
				{{ __("Goals") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Performance',
					params: { tab: 'feedback' },
				}"
			>
				{{ __("Feedback") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Skills',
					params: { tab: 'skill-maps' },
				}"
			>
				{{ __("Skills") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Skills',
					params: { tab: 'gap' },
				}"
			>
				{{ __("Skill Gap") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Talent',
					params: { tab: 'succession' },
				}"
			>
				{{ __("Succession") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Talent',
					params: { tab: 'pools' },
				}"
			>
				{{ __("Talent Pools") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Training',
					params: { tab: 'requests' },
				}"
			>
				{{ __("Training Needs") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Training',
					params: { tab: 'plans' },
				}"
			>
				{{ __("Training Plans") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Training',
					params: { tab: 'events' },
				}"
			>
				{{ __("Training Sessions") }}
			</BSidebarLink>
		</AppSidebarGroup>

		<!-- ======================================================= -->
		<!-- ANALYTIQUE                                               -->
		<!-- ======================================================= -->

		<AppSidebarGroup
			:label="__('Analytics')"
			icon="lucide-bar-chart-3"
			storage-key="analytics"
			route-prefix="/analytics"
		>
			<BSidebarLink
				:to="{
					name: 'Analytics',
					params: { tab: 'headcount' },
				}"
			>
				{{ __("Headcount") }}
			</BSidebarLink>

			<BSidebarLink
				:to="{
					name: 'Analytics',
					params: { tab: 'reports' },
				}"
			>
				{{ __("Reports") }}
			</BSidebarLink>
		</AppSidebarGroup>

	</template>
</template>
