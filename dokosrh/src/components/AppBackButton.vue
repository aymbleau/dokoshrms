<script setup>
// Shared icon-only back control. The accessible label remains available to
// assistive technology while the arrow stays visually prominent.
import { RouterLink, useRouter } from "vue-router";
import { ArrowLeft } from "lucide-vue-next";

const props = defineProps({
	label: { type: String, default: "" },
	to: { type: [Object, String], default: null },
});

const router = useRouter();

function onBack() {
	if (!props.to) router.back();
}
</script>

<template>
	<component
		:is="to ? RouterLink : 'button'"
		:to="to || undefined"
		:type="to ? undefined : 'button'"
		:aria-label="label || __('Go back')"
		class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-4 border border-outline-gray-2 bg-surface-white text-ink-gray-7 transition-colors hover:bg-surface-gray-1 hover:text-ink-gray-9 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
		@click="onBack"
	>
		<ArrowLeft class="h-4 w-4" aria-hidden="true" />
	</component>
</template>
