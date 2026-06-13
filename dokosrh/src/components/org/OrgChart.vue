<script setup>
// Graphical organizational chart for the Directory. Loads the root level (scoped
// server-side: HR/Admin see the org tops, a manager sees themselves) and renders
// a recursive tree of OrgNodes whose children lazy-load on expand.
import { computed, onMounted } from "vue";
import { orgRoots } from "@/data/directory";
import AppEmptyState from "@/components/AppEmptyState.vue";
import "./orgChart.css";

const roots = computed(() => orgRoots.data || []);

onMounted(() => {
	if (!orgRoots.fetched) orgRoots.fetch();
});
</script>

<template>
	<div>
		<div v-if="orgRoots.loading && !roots.length" class="py-8 text-center text-gray-500">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!roots.length"
			:title="__('No employees')"
			:description="__('There is no one to show in the org chart.')"
		/>
		<div v-else class="overflow-x-auto pb-4">
			<ul class="org-tree">
				<OrgNode v-for="node in roots" :key="node.id" :node="node" />
			</ul>
		</div>
	</div>
</template>
