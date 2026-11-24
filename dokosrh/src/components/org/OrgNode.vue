<script setup>
// One employee in the org chart. Recursive: expanding lazy-loads the node's
// direct reports and renders them as child OrgNodes. Clicking the card opens the
// employee's detail page.
//
// When the chart is editable (HR/Admin, provided via the "orgChart" context) the
// card is draggable and acts as a drop target: dropping another card here makes
// that employee report to this one.
import { ref, computed, inject } from "vue";
import { RouterLink } from "vue-router";
import { Button, Dialog } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import { makeOrgChildren } from "@/data/directory";
import { recordRoute } from "@/utils/recordRoute";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const props = defineProps({
	node: { type: Object, required: true },
});

const expanded = ref(false);
const childrenResource = makeOrgChildren();
const children = computed(() => childrenResource.data || []);

// Drag-and-drop context provided by OrgChart (absent when not editable).
const org = inject("orgChart", null);
const editable = computed(() => !!org?.editable?.value);
const isDragging = computed(() => org?.draggingId?.value === props.node.id);
const isDropTarget = ref(false);
const showManagerDialog = ref(false);
const selectedManager = ref("");
const makeTopLevel = ref(false);
const savingManager = ref(false);
const managerField = {
	fieldname: "reports_to",
	label: __("Manager"),
	fieldtype: "Link",
	options: "Employee",
};
const managerFilters = computed(() => ({ name: ["!=", props.node.id] }));

function openManagerDialog() {
	selectedManager.value = props.node.reports_to || "";
	makeTopLevel.value = !props.node.reports_to;
	showManagerDialog.value = true;
}

async function saveManager() {
	savingManager.value = true;
	try {
		const updated = await org.move(
			props.node.id,
			makeTopLevel.value ? null : selectedManager.value,
		);
		if (updated) showManagerDialog.value = false;
	} finally {
		savingManager.value = false;
	}
}

function toggle() {
	expanded.value = !expanded.value;
	// Fetch direct reports the first time the node is opened.
	if (expanded.value && !childrenResource.fetched) {
		childrenResource.fetch({ parent: props.node.id });
	}
}

// A drag can drop here only when editing and the card isn't the one being moved.
function canDrop() {
	return editable.value && org?.draggingId?.value && org.draggingId.value !== props.node.id;
}

function onDragStart(e) {
	if (!editable.value) return;
	org.draggingId.value = props.node.id;
	e.dataTransfer.effectAllowed = "move";
	e.dataTransfer.setData("text/plain", props.node.id);
}

function onDragEnd() {
	if (org) org.draggingId.value = null;
	isDropTarget.value = false;
}

function onDragOver(e) {
	if (canDrop()) {
		e.preventDefault();
		e.dataTransfer.dropEffect = "move";
	}
}

function onDrop() {
	const dragged = org?.draggingId?.value;
	isDropTarget.value = false;
	if (canDrop()) org.move(dragged, props.node.id);
}
</script>

<template>
	<li>
		<div class="flex flex-col items-center">
			<RouterLink
				:to="recordRoute('Employee', node.id)"
				class="org-card flex w-48 cursor-pointer items-center gap-3 rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-3 text-left transition hover:border-outline-gray-3 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				:class="{
					'org-card--dragging': isDragging,
					'org-card--drop': isDropTarget,
					'cursor-grab': editable,
				}"
				:draggable="editable"
				@dragstart="onDragStart"
				@dragend="onDragEnd"
				@dragover="onDragOver"
				@dragenter="canDrop() && (isDropTarget = true)"
				@dragleave="isDropTarget = false"
				@drop.prevent.stop="onDrop"
			>
				<BAvatar :label="node.name" :image="node.image" size="lg" />
				<div class="min-w-0">
					<div class="truncate text-sm font-medium text-ink-gray-9">{{ node.name }}</div>
					<div class="truncate text-xs text-ink-gray-5">{{ node.title || __("—") }}</div>
				</div>
			</RouterLink>

			<Button
				v-if="editable"
				variant="ghost"
				size="sm"
				class="mt-1"
				@click="openManagerDialog"
			>
				{{ __("Change manager") }}
			</Button>

			<button
				v-if="node.expandable"
				type="button"
				class="mt-1 flex items-center gap-1 rounded px-2 py-0.5 text-xs text-ink-gray-5 hover:bg-surface-gray-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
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
			class="py-2 text-center text-xs text-ink-gray-4"
		>
			{{ __("Loading…") }}
		</div>
		<ul v-else-if="expanded && children.length">
			<OrgNode v-for="child in children" :key="child.id" :node="child" />
		</ul>

		<Dialog v-model="showManagerDialog" :title="__('Change manager')">
			<template #default>
				<div class="space-y-4">
					<p class="text-sm text-ink-gray-6">
						{{ __("Choose who {0} reports to.", [node.name]) }}
					</p>
					<label class="flex items-center gap-2 text-sm text-ink-gray-7">
						<input v-model="makeTopLevel" type="checkbox" />
						{{ __("Make this employee top-level") }}
					</label>
					<ProfileFieldControl
						v-if="!makeTopLevel"
						v-model="selectedManager"
						:field="managerField"
						:filters="managerFilters"
						trigger="button"
					/>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button variant="ghost" @click="showManagerDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="savingManager"
						:disabled="!makeTopLevel && !selectedManager"
						@click="saveManager"
					>
						{{ __("Save changes") }}
					</Button>
				</div>
			</template>
		</Dialog>
	</li>
</template>
