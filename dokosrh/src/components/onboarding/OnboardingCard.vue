<template>
	<div class="rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-4">
		<div class="flex justify-between gap-3">
			<div>
				<h2 class="font-semibold text-ink-gray-9">
					{{ onboarding.employee_name }}
				</h2>
				<div class="text-sm text-ink-gray-5">{{ onboarding.designation }}</div>
				<div class="text-sm text-ink-gray-5">{{ onboarding.department }}</div>
			</div>
			<Badge>{{ onboarding.boarding_status }}</Badge>
		</div>

		<div class="mt-4">
			<div class="mb-1 flex justify-between text-sm">
				<span>{{ __("Progress") }}</span>
				<span>{{ onboarding.completed_tasks || 0 }} / {{ onboarding.total_tasks || 0 }}</span>
			</div>
			<div class="h-2 rounded bg-gray-200">
				<div class="h-2 rounded bg-green-500" :style="{ width: `${progress}%` }" />
			</div>
		</div>

		<div class="mt-4 text-sm text-ink-gray-5">
			{{ __("Joining date") }}: {{ onboarding.date_of_joining }}
		</div>

		<div class="mt-4 flex justify-end">
			<Button variant="solid" @click="open">{{ __("Open") }}</Button>
		</div>
	</div>
</template>

<script setup>
// __ is a global (used unimported everywhere else in the app, e.g. RecordHero,
// AreaPage) — inject("$translate") isn't the app's actual injection key and
// will likely resolve to undefined. Dropped it, use __ directly like the rest
// of the codebase.
import { computed } from "vue";
import { useRouter } from "vue-router";

const props = defineProps({
	onboarding: { type: Object, required: true },
});

const router = useRouter();

const progress = computed(() => {
	if (!props.onboarding.total_tasks) return 0;
	return Math.round((props.onboarding.completed_tasks / props.onboarding.total_tasks) * 100);
});

function open() {
	// Dedicated route, not the generic Record page — OnboardingDetail.vue is a
	// bespoke screen (task-based checklist + progress ring), same precedent as
	// People -> EmployeeDetail deviating from Record via getRowRoute.
	router.push({ name: "OnboardingDetail", params: { name: props.onboarding.name } });
}
</script>