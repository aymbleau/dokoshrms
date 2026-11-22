<script setup>
import { Breadcrumbs } from "frappe-ui";

defineProps({
	items: { type: Array, default: () => [] },
});
</script>

<template>
	<nav v-if="items.length" :aria-label="__('Breadcrumb')" class="min-w-0">
		<Breadcrumbs class="h-7 min-w-0" :items="items" />
	</nav>
</template>
