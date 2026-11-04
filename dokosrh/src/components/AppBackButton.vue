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
		class="inline-flex items-center gap-1 text-sm text-ink-gray-5 hover:text-ink-gray-7 flex-nowrap"
		@click="onBack"
	>
		<ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
		{{ label || __("Go back") }}
	</component>
</template>
