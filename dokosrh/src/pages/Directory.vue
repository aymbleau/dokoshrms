<script setup>
// Employee directory — searchable list, plus a graphical org-chart view.
// Both views are scoped server-side to who the user may see. Read-only; opening
// an employee drills into their detail page.
import { ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { TabButtons } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import { allEmployees } from "@/data/directory";
import AppEmptyState from "@/components/AppEmptyState.vue";
import SectionCard from "@/components/SectionCard.vue";
import OrgChart from "@/components/org/OrgChart.vue";
import { recordRoute } from "@/utils/recordRoute";

const router = useRouter();
const route = useRoute();
const query = ref("");
const view = computed({
	get: () => (route.query.view === "org" ? "org" : "list"),
	set: (value) => router.replace({ query: value === "org" ? { view: "org" } : {} }),
});
const viewOptions = [
	{ label: __("List"), value: "list", iconLeft: "lucide-list" },
	{ label: __("Org chart"), value: "org", iconLeft: "lucide-network" },
];

const employees = computed(() => {
	const all = (allEmployees.data || []).filter((e) => e.status === "Active");
	const q = query.value.trim().toLowerCase();
	if (!q) return all;
	return all.filter((e) =>
		[e.employee_name, e.designation, e.department]
			.filter(Boolean)
			.some((v) => v.toLowerCase().includes(q)),
	);
});

function openEmployee(name) {
	router.push(recordRoute("Employee", name));
}
</script>

<template>
	<BPage>
		<BHeader :title="view === 'org' ? __('Organizational Chart') : __('Directory')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'Home' }" />
					<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: view === 'org' ? __('Organizational Chart') : __('Directory') }]" />
				</div>
			</template>
		</BHeader>

		<SectionCard>
			<template #actions>
				<TabButtons v-model="view" :options="viewOptions" />
			</template>

			<div class="max-w-sm" v-show="view === 'list'">
				<FormControl
					type="text"
					:placeholder="__('Search by name, role, department…')"
					v-model="query"
				/>
			</div>

			<!-- List view -->
			<template v-if="view === 'list'">
				<div
					v-if="allEmployees.loading && !employees.length"
					class="py-8 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>
				<AppEmptyState
					v-else-if="!employees.length"
					icon="lucide-users"
					:title="__('No employees')"
					:description="__('No active employee matches your search.')"
				/>
				<div v-else class="mt-3 divide-y divide-outline-gray-1">
					<div
						v-for="emp in employees"
						:key="emp.name"
						role="button"
						tabindex="0"
						class="flex w-full cursor-pointer items-center gap-3 py-3 text-left transition-colors hover:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="openEmployee(emp.name)"
						@keydown.enter.prevent="openEmployee(emp.name)"
						@keydown.space.prevent="openEmployee(emp.name)"
					>
						<BAvatar :label="emp.employee_name" :image="emp.image" size="lg" />
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								{{ emp.employee_name }}
							</div>
							<div class="truncate text-xs text-ink-gray-5">
								{{ emp.designation || __("—") }}
								<span v-if="emp.department"> · {{ emp.department }}</span>
							</div>
						</div>
					</div>
				</div>
			</template>

			<!-- Org-chart view -->
			<div v-else class="mt-3">
				<OrgChart />
			</div>
		</SectionCard>
	</BPage>
</template>
