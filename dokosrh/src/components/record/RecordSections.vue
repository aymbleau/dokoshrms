<script setup>
// A document's sections, grouped by the DocType's own Tab Breaks.
//
// Doctypes like Job Applicant, Employee or Expense Claim carry 4–6 Tab Breaks and
// dozens of fields; rendering them as one long stack buries everything below the
// fold. The server already returns each section's `tab`, so we mirror desk's own
// tabbing here. Doctypes with no Tab Break render as a plain stack — no tab bar
// appears for a single group.
//
// Shared by the record page and the Employee file's Overview so both edit
// identically. Owns the section refs and answers "is anything dirty?" for the
// parent's navigation guards.
import { computed, ref, watch } from "vue";
import RecordSection from "@/components/record/RecordSection.vue";

const props = defineProps({
	sections: { type: Array, default: () => [] },
	record: { type: Object, default: () => ({}) },
	editable: { type: Boolean, default: false },
	editing: { type: String, default: null },
	saving: { type: Boolean, default: false },
	error: { type: String, default: "" },
	statusField: { type: String, default: "" },
	lockedFields: { type: Array, default: () => [] },
	// Section columns on wide screens. The record page gives us two thirds of the
	// width, the Employee file the whole of it.
	columns: { type: Number, default: 2 },
});

const emit = defineEmits(["edit", "cancel", "save"]);

// Plain object, NOT reactive: written from a :ref callback during patch, and only
// read from event handlers and route guards.
const sectionRefs = {};

const groups = computed(() => {
	const byTab = new Map();
	for (const section of props.sections) {
		// Group on the Tab Break's fieldname, not its translated label: two tabs can
		// share a label, and a label changes with the viewer's language.
		const key = section.tab_key || "";
		if (!byTab.has(key)) byTab.set(key, { key, label: section.tab, sections: [] });
		byTab.get(key).sections.push(section);
	}
	return [...byTab.values()];
});

const showTabs = computed(() => groups.value.length > 1);

const activeGroup = ref(null);
watch(
	groups,
	(list) => {
		if (!list.some((g) => g.key === activeGroup.value))
			activeGroup.value = list[0]?.key ?? null;
	},
	{ immediate: true },
);

const visibleSections = computed(() => {
	if (!showTabs.value) return props.sections;
	return groups.value.find((g) => g.key === activeGroup.value)?.sections || [];
});

// Editing is exclusive across the whole document, so a section left open on
// another tab would be invisible but still dirty. Follow it instead.
watch(
	() => props.editing,
	(key) => {
		if (!key || !showTabs.value) return;
		const owner = groups.value.find((g) => g.sections.some((s) => s.key === key));
		if (owner) activeGroup.value = owner.key;
	},
);

const gridClass = computed(() =>
	props.columns >= 2 ? "grid grid-cols-1 gap-3 xl:grid-cols-2" : "grid grid-cols-1 gap-3",
);

function isDirty() {
	return Object.values(sectionRefs).some((section) => section?.dirty);
}

defineExpose({ isDirty });
</script>

<template>
	<div class="space-y-3">
		<nav
			v-if="showTabs"
			class="flex gap-1 overflow-x-auto border-b border-outline-gray-2"
			:aria-label="__('Sections')"
		>
			<button
				v-for="group in groups"
				:key="group.key"
				type="button"
				:aria-current="group.key === activeGroup ? 'page' : undefined"
				class="whitespace-nowrap border-b-2 px-3 py-1.5 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 motion-reduce:transition-none"
				:class="
					group.key === activeGroup
						? 'border-[color:var(--area-ink,#1f2937)] text-[color:var(--area-ink,#1f2937)]'
						: 'border-transparent text-ink-gray-5 hover:text-ink-gray-8'
				"
				@click="activeGroup = group.key"
			>
				{{ group.label || __("Details") }}
			</button>
		</nav>

		<div :class="gridClass">
			<RecordSection
				v-for="section in visibleSections"
				:key="section.key"
				:ref="(el) => (sectionRefs[section.key] = el)"
				:section="section"
				:record="record"
				:status-field="statusField"
				:locked-fields="lockedFields"
				:editable="editable"
				:editing="editing === section.key"
				:saving="saving"
				:error="editing === section.key ? error : ''"
				@edit="emit('edit', $event)"
				@cancel="emit('cancel')"
				@save="emit('save', $event)"
			/>
		</div>
	</div>
</template>
