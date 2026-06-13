<script setup>
// One employee in the org chart. Recursive: expanding lazy-loads the node's
// direct reports and renders them as child OrgNodes. Read-only; clicking the
// card opens the employee's detail page.
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { BAvatar } from "dokos-ui";
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import { makeOrgChildren } from "@/data/directory";

const props = defineProps({
	node: { type: Object, required: true },
});

const router = useRouter();
const expanded = ref(false);
const childrenResource = makeOrgChildren();
const children = computed(() => childrenResource.data || []);

function openEmployee() {
	router.push({ name: "EmployeeDetail", params: { employee: props.node.id } });
}

function toggle() {
	expanded.value = !expanded.value;
	// Fetch direct reports the first time the node is opened.
	if (expanded.value && !childrenResource.fetched) {
		childrenResource.fetch({ parent: props.node.id });
	}
}
</script>

<template>
	<li>
		<div class="flex flex-col items-center">
			<div
				role="button"
				tabindex="0"
				class="org-card flex w-48 cursor-pointer items-center gap-3 rounded-lg border border-gray-200 bg-white p-3 text-left transition hover:border-gray-300 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-400"
				@click="openEmployee"
				@keydown.enter.prevent="openEmployee"
				@keydown.space.prevent="openEmployee"
			>
				<BAvatar :label="node.name" :image="node.image" size="lg" />
				<div class="min-w-0">
					<div class="truncate text-sm font-medium text-gray-900">{{ node.name }}</div>
					<div class="truncate text-xs text-gray-500">{{ node.title || __("—") }}</div>
				</div>
			</div>

			<button
				v-if="node.expandable"
				type="button"
				class="mt-1 flex items-center gap-1 rounded px-2 py-0.5 text-xs text-gray-500 hover:bg-gray-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-400"
				:aria-expanded="expanded"
				:aria-label="expanded ? __('Collapse reports') : __('Show reports')"
				@click="toggle"
			>
				<component :is="expanded ? ChevronDown : ChevronRight" class="h-3.5 w-3.5" />
				{{ node.connections }}
			</button>
		</div>

		<div
			v-if="expanded && childrenResource.loading"
			class="py-2 text-center text-xs text-gray-400"
		>
			{{ __("Loading…") }}
		</div>
		<ul v-else-if="expanded && children.length">
			<OrgNode v-for="child in children" :key="child.id" :node="child" />
		</ul>
	</li>
</template>
