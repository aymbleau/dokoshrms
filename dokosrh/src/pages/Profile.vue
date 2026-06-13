<script setup>
// My Profile — the current employee's key details. Read-only in v1
// (permitted-field editing is a planned follow-up).
import { computed } from "vue";
import { BAvatar } from "dokos-ui";
import { session } from "@/data/session";
import AppEmptyState from "@/components/AppEmptyState.vue";

const emp = computed(() => session.employee || null);
const user = computed(() => session.user || null);

const rows = computed(() => {
	if (!emp.value) return [];
	return [
		{ label: __("Employee ID"), value: emp.value.name },
		{ label: __("Designation"), value: emp.value.designation },
		{ label: __("Department"), value: emp.value.department },
		{ label: __("Company"), value: emp.value.company },
		{ label: __("Reports to"), value: emp.value.reports_to },
	].filter((r) => r.value);
});
</script>

<template>
	<BPage>
		<BHeader :title="__('My Profile')" />

		<AppEmptyState
			v-if="!emp"
			icon="user"
			:title="__('No employee profile')"
			:description="__('Your user is not linked to an employee record yet.')"
		/>

		<div v-else class="max-w-xl space-y-4">
			<div class="flex items-center gap-4 rounded-lg border border-gray-200 bg-white p-4">
				<BAvatar :label="emp.employee_name" :image="user?.user_image" size="2xl" />
				<div class="min-w-0">
					<div class="truncate text-lg font-semibold text-gray-900">
						{{ emp.employee_name }}
					</div>
					<div class="truncate text-sm text-gray-500">{{ emp.designation }}</div>
				</div>
			</div>

			<dl class="divide-y divide-gray-100 rounded-lg border border-gray-200 bg-white">
				<div
					v-for="row in rows"
					:key="row.label"
					class="flex items-center justify-between gap-4 px-4 py-3"
				>
					<dt class="text-sm text-gray-500">{{ row.label }}</dt>
					<dd class="truncate text-sm font-medium text-gray-900">{{ row.value }}</dd>
				</div>
			</dl>
		</div>
	</BPage>
</template>
