<script setup>
// Error placeholder for a failed resource. Built on AppEmptyState so a failure
// reads like the rest of the app rather than a stray red banner, and generalises
// the one-off "Not permitted" branch that EmployeeDetail.vue grew.
//
// 401s never reach here — main.js redirects to the login page — so this covers
// permission denials, server errors and network failures.
import { computed } from "vue";
import { errorMessage, isPermissionError } from "@/utils/errors";
import AppEmptyState from "@/components/AppEmptyState.vue";

const props = defineProps({
	error: { type: Object, default: null },
	// Passing a retry handler renders a "Try again" button.
	retry: { type: Function, default: undefined },
});

const forbidden = computed(() => isPermissionError(props.error));
// Spell out the `lucide-` prefix: BIcon composes the class at runtime, but Tailwind
// only emits an icon utility it can find as literal text while scanning sources.
// A bare "lock" here would render an empty span.
const icon = computed(() => (forbidden.value ? "lucide-lock" : "lucide-alert-triangle"));
const title = computed(() => (forbidden.value ? __("Not permitted") : __("Something went wrong")));
const description = computed(
	() =>
		errorMessage(props.error) ||
		(forbidden.value
			? __("You are not allowed to view this.")
			: __("This section could not be loaded.")),
);
</script>

<template>
	<div role="alert">
		<AppEmptyState :icon="icon" :title="title" :description="description">
			<Button v-if="retry" variant="subtle" :label="__('Try again')" @click="retry()" />
		</AppEmptyState>
	</div>
</template>
