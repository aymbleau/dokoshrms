<script setup>
// Employee directory — searchable list, plus a graphical org-chart view.
// Both views are scoped server-side to who the user may see. Read-only; opening
// an employee drills into their detail page.
import { ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { BAvatar } from "dokos-ui";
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
		<BHeader :title="view === 'org' ? __('Organizational Chart') : __('Directory')" />

		<SectionCard>
			<template #actions>
				<div
					class="inline-flex rounded-lg border border-outline-gray-2 bg-surface-gray-2 p-0.5"
				>
					<button
						type="button"
						class="rounded-md px-3 py-1 text-sm font-medium transition"
						:class="
							view === 'list'
								? 'bg-[var(--surface-white)] text-ink-gray-9 shadow-sm'
								: 'text-ink-gray-5'
						"
						:aria-pressed="view === 'list'"
						@click="view = 'list'"
					>
						{{ __("List") }}
					</button>
					<button
						type="button"
						class="rounded-md px-3 py-1 text-sm font-medium transition"
						:class="
							view === 'org'
								? 'bg-[var(--surface-white)] text-ink-gray-9 shadow-sm'
								: 'text-ink-gray-5'
						"
						:aria-pressed="view === 'org'"
						@click="view = 'org'"
					>
						{{ __("Org chart") }}
					</button>
				</div>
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
				<div v-else class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
					<div
						v-for="emp in employees"
						:key="emp.name"
						role="button"
						tabindex="0"
						class="flex cursor-pointer items-center gap-3 rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-3 transition hover:border-outline-gray-3 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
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
