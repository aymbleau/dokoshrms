<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import { Calendar, CreditCard, BookOpen, User, FolderOpen } from "lucide-vue-next";
import { session } from "@/data/session";
import { dashboard } from "@/data/dashboard";
import AppErrorState from "@/components/AppErrorState.vue";
import SectionCard from "@/components/SectionCard.vue";
import EmployeePlanning from "@/components/planning/EmployeePlanning.vue";

const router = useRouter();

const greetingName = computed(
	() => session.employee?.first_name || session.user?.first_name || "",
);

const data = computed(() => dashboard.data || {});
const failed = computed(() => Boolean(dashboard.error) && !dashboard.data);

const quickActions = computed(() => {
	const actions = [
		{ label: __("Ma fiche"), icon: User, to: { name: "MyProfile" } },
		{ label: __("Request leave"), icon: Calendar, to: { name: "MyLeave" } },
		{ label: __("New expense"), icon: CreditCard, to: { name: "MyExpenses" } },
		{ label: __("Mes documents"), icon: FolderOpen, to: { name: "MyDocuments" } },
		{ label: __("My Training"), icon: BookOpen, to: { name: "MyTraining" } },
	];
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
					<button
						v-for="action in quickActions"
						:key="action.label"
						type="button"
						class="inline-flex items-center gap-2 rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] px-3.5 py-2 text-sm font-medium text-ink-gray-8 transition hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="router.push(action.to)"
					>
						<component :is="action.icon" class="h-4 w-4 text-ink-gray-5" />
						{{ action.label }}
					</button>
				</div>
			</SectionCard>

			<!-- Planning (Leaves + Shifts) -->
			<EmployeePlanning />
		</template>
	</BPage>
</template>