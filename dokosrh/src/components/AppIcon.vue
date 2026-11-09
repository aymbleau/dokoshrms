<script setup>
import { computed } from "vue";
import { Icon } from "frappe-ui";

const props = defineProps({
	name: { type: [String, Object], default: null },
});

const icon = computed(() => {
	if (typeof props.name !== "string" || !props.name) return props.name;
	return props.name.startsWith("lucide-") ? props.name : `lucide-${props.name}`;
});
</script>

<template>
	<Icon :name="icon" v-bind="$attrs" />
</template>
