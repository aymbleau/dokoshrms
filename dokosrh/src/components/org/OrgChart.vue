<script setup>
// Graphical organizational chart for the Directory. Loads the root level (scoped
// server-side: HR/Admin see the org tops, a manager sees themselves) and renders
// a recursive tree of OrgNodes whose children lazy-load on expand.
//
// For HR/Admin the chart is also editable: dragging an employee's card onto
// another card reassigns their manager (reports_to); dropping on the "top level"
// zone clears it. The move is persisted server-side, then the whole tree is
// remounted so lazy-loaded subtrees reflect the new hierarchy.
import { computed, onMounted, provide, ref } from "vue";
import { toast } from "frappe-ui";
import { orgRoots, setReportsTo } from "@/data/directory";
import { session } from "@/data/session";
import AppEmptyState from "@/components/AppEmptyState.vue";
import "./orgChart.css";

const roots = computed(() => orgRoots.data || []);
const editable = computed(() => session.isHR);
const draggingId = ref(null);
const reloadKey = ref(0); // bumped to remount the tree after a move
const overRoot = ref(false);

onMounted(() => {
	if (!orgRoots.fetched) orgRoots.fetch();
});

async function move(employee, newParent) {
	if (!employee || employee === newParent) return false;
	try {
		await setReportsTo.submit({ employee, reports_to: newParent || "" });
		toast.success(__("Reporting line updated"));
		// Reload the roots and remount the tree so already-expanded subtrees,
		// each backed by its own lazy resource, reflect the move.
		orgRoots.reload();
		reloadKey.value++;
		return true;
	} catch (e) {
		toast.error(setReportsTo.error?.messages?.[0] || __("Could not move employee"));
		return false;
	} finally {
		draggingId.value = null;
	}
}

// Drop context shared with every OrgNode via inject.
provide("orgChart", { editable, draggingId, move });

function onRootDrop() {
	overRoot.value = false;
	if (editable.value && draggingId.value) move(draggingId.value, null);
}
</script>

<template>
	<div>
		<div v-if="orgRoots.loading && !roots.length" class="py-8 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!roots.length"
			icon="lucide-users"
			:title="__('No employees')"
			:description="__('There is no one to show in the org chart.')"
		/>
		<div v-else class="overflow-x-auto pb-4">
			<p v-if="editable" class="mb-3 text-xs text-ink-gray-5">
				{{ __("Drag a card onto a manager to reassign who they report to.") }}
			</p>

			<!-- Drop zone to promote someone to top level (clear reports_to). Only
			     useful while a drag is in progress for an HR user. -->
			<div
				v-if="editable && draggingId"
				class="mb-3 rounded-lg border-2 border-dashed px-3 py-2 text-center text-xs transition"
				:class="
					overRoot
						? 'border-outline-gray-4 bg-surface-gray-2 text-ink-gray-7'
						: 'border-outline-gray-3 text-ink-gray-4'
				"
				@dragover.prevent="overRoot = true"
				@dragleave="overRoot = false"
				@drop.prevent="onRootDrop"
			>
				{{ __("Drop here to make top-level (no manager)") }}
			</div>

			<ul :key="reloadKey" class="org-tree">
				<OrgNode v-for="node in roots" :key="node.id" :node="node" />
			</ul>
		</div>
	</div>
</template>
