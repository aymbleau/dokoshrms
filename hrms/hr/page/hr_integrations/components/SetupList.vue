<script setup>
import { Badge, Button } from "frappe-ui";
import Panel from "./Panel.vue";
import { STEPS } from "../utils.js";

// How the connection is set up, one row per step, with the action that does it.

defineProps({
	rows: { type: Array, required: true },
	allowed: { type: Function, required: true },
	running: { type: String, default: null },
});
const emit = defineEmits(["trigger"]);
</script>

<template>
	<Panel :title="__('Setup')" flush>
		<ul class="divide-y divide-outline-gray-1">
			<li v-for="row in rows" :key="row.id" class="flex items-center gap-3 px-4 py-3">
				<div class="min-w-0 flex-1">
					<p
						class="flex flex-wrap items-center gap-2 text-sm font-medium text-ink-gray-9"
					>
						{{ row.label }}
						<Badge
							v-if="STEPS[row.status]"
							:label="STEPS[row.status].label"
							:theme="STEPS[row.status].theme"
							size="sm"
						/>
					</p>
					<p class="text-xs text-ink-gray-5">{{ row.description }}</p>
				</div>
				<Button
					v-if="allowed(row.action)"
					:label="row.action.label"
					:loading="running === row.action.id"
					@click="emit('trigger', row.action)"
				/>
			</li>
		</ul>
	</Panel>
</template>
