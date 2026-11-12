<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Button } from "frappe-ui";
import { Calendar, CreditCard, BookOpen, User, FolderOpen, LogIn, LogOut } from "lucide-vue-next";
import { session } from "@/data/session";
import { dashboard } from "@/data/dashboard";
import { checkinStatus } from "@/data/attendance";
import AppErrorState from "@/components/AppErrorState.vue";
import SectionCard from "@/components/SectionCard.vue";
import EmployeePlanning from "@/components/planning/EmployeePlanning.vue";
import AttendancePunchDialog from "@/components/attendance/AttendancePunchDialog.vue";

const router = useRouter();
const showPunchDialog = ref(false);

const greetingName = computed(
	() => session.employee?.first_name || session.user?.first_name || "",
);

const data = computed(() => dashboard.data || {});
const failed = computed(() => Boolean(dashboard.error) && !dashboard.data);
const nextLog = computed(() => checkinStatus.data?.next_log_type || "IN");

const quickActions = computed(() => {
	const actions = [
		{ label: __("Ma fiche"), icon: User, to: { name: "MyProfile" } },
		{ label: __("Request leave"), icon: Calendar, to: { name: "MyLeave" } },
		{ label: __("New expense"), icon: CreditCard, to: { name: "MyExpenses" } },
		{ label: __("Mes documents"), icon: FolderOpen, to: { name: "MyDocuments" } },
		{ label: __("My Training"), icon: BookOpen, to: { name: "MyTraining" } },
	];
	if (session.employee?.name && checkinStatus.data?.allowed) {
		actions.unshift({
			label: nextLog.value === "IN" ? __("Check in") : __("Check out"),
			icon: nextLog.value === "IN" ? LogIn : LogOut,
			punch: true,
		});
	}
	return actions;
});
</script>

<template>
	<BPage>
		<BHeader :title="greetingName ? __('Hello, {0}', [greetingName]) : __('Home')" />

		<AppErrorState v-if="failed" :error="dashboard.error" :retry="() => dashboard.fetch()" />

		<template v-else>
			<div class="mb-6">
				<div class="flex items-center gap-2 text-sm text-ink-gray-5">
					<span
						class="flex h-7 w-7 items-center justify-center rounded-lg bg-surface-gray-2"
					>
						<svg
							class="h-4 w-4"
							viewBox="0 0 24 24"
							fill="none"
							stroke="currentColor"
							stroke-width="2"
						>
							<path d="M20 21a8 8 0 0 0-16 0" />
							<circle cx="12" cy="7" r="4" />
						</svg>
					</span>
					{{ __("My Space") }}
				</div>
				<p class="mt-1 text-sm text-ink-gray-5">
					{{ __("Here's what's happening today") }}
				</p>
			</div>

			<!-- Quick Actions -->
			<SectionCard :title="__('Actions rapides')">
				<div class="flex flex-wrap gap-2">
					<Button
						v-for="action in quickActions"
						:key="action.label"
						variant="outline"
						@click="action.punch ? (showPunchDialog = true) : router.push(action.to)"
					>
						<template #prefix>
							<component :is="action.icon" class="h-4 w-4" />
						</template>
						{{ action.label }}
					</Button>
				</div>
			</SectionCard>

			<!-- Planning (Leaves + Shifts) -->
			<EmployeePlanning />
		</template>
		<AttendancePunchDialog
			v-model="showPunchDialog"
			:log-type="nextLog"
		/>
	</BPage>
</template>
