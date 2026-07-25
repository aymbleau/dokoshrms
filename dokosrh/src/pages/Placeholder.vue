<script setup>
// Temporary stub for routes that are scaffolded but not yet built.
// Each phase replaces the relevant route's component with a real page.
import { computed } from "vue";
import { useRoute } from "vue-router";
import AppEmptyState from "@/components/AppEmptyState.vue";

const route = useRoute();
const title = computed(() => route.meta?.title || String(route.name || ""));
</script>

<template>
	<BPage>
		<BHeader :title="__(title)" />
		<AppEmptyState
			icon="lucide-wrench"
			:title="__('Coming soon')"
			:description="__('This area is being built.')"
		/>
	</BPage>
</template>
