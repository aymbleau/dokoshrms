<script setup>
// Shared "back" control: ArrowLeft icon + "Go back" label (FR: "Retour en
// arrière"). Navigates to `to` when provided, otherwise goes back in history.
// Replaces the icon-only BBackButton from dokos-ui so the label stays visible.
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
		class="inline-flex flex-nowrap items-center gap-1 rounded px-1 py-1 text-sm text-ink-gray-6 transition-colors hover:text-ink-gray-9 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
		@click="onBack"
	>
		<ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
		{{ label || __("Go back") }}
	</component>
</template>
