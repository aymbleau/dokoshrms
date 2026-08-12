<script setup>
// The shell for an HR functional area (Recruitment, Leaves, …). Driven entirely by
// a per-area config object: a header with summary number-cards and a Setup gear, a
// router-driven tab bar, and the active tab's content. Tabs show transactions and
// core masters (ResourceListTab by default, or a bespoke component); all
// configuration lives behind the Setup gear (SetupDialog).
//
// Active tab comes from the `:tab` route param so tabs are deep-linkable.
// Area config shape:
//   { key, label, icon, routeName, basePath,
//     tabs: [{ name, label, config?, component?, props? }],
//     setup?: { title, sections },
//     summary?: { resource, widgets: [{ key, label }] } }
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute } from "vue-router";
import { Dropdown } from "frappe-ui";
import { Settings, Wrench } from "lucide-vue-next";
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";
import ResourceListTab from "@/components/area/ResourceListTab.vue";
import SetupDialog from "@/components/area/SetupDialog.vue";
import AreaDashboard from "@/components/area/AreaDashboard.vue";
import LifecycleDashboard from "@/components/lifecycle/LifecycleDashboard.vue";
import TrainingDashboard from "@/components/training/TrainingDashboard.vue";


const props = defineProps({
	area: { type: Object, required: true },
});

const route = useRoute();
const isDashboard = computed(() => !route.params.tab);
const tabs = computed(() => props.area.tabs || []);
const activeTab = computed(
	() => tabs.value.find((t) => t.name === route.params.tab) || tabs.value[0],
);

const showSetup = ref(false);

// Optional area "Tools": each is either a bespoke dialog component or a desk
// hand-off (href). Dialog tools toggle an open flag keyed by tool.key.
const tools = computed(() => props.area.tools || []);
const toolOpen = reactive({});
function runTool(tool) {
	if (tool.href) {
		window.open(tool.href, "_blank", "noopener");
		return;
	}
	if (tool.dialog) toolOpen[tool.key] = true;
}
const toolOptions = computed(() =>
	tools.value.map((t) => ({ label: t.label, onClick: () => runTool(t) })),
);

const summaryItems = computed(() => {
	const summary = props.area.summary;
	if (!summary) return [];
	const data = summary.resource?.data || {};
	return (summary.widgets || []).map((w) => ({
		key: w.key,
		label: w.label,
		value: data[w.key],
	}));
});

onMounted(() => {
	props.area.summary?.resource?.fetch?.();
});
</script>

<template>
	<BPage>
		<BHeader :title="area.label">
			<template #actions>
				<Dropdown v-if="tools.length" :options="toolOptions">
					<Button variant="subtle">
						<template #prefix>
							<Wrench class="h-4 w-4" />
						</template>
						{{ __("Tools") }}
					</Button>
				</Dropdown>
				<Button v-if="area.setup" variant="subtle" @click="showSetup = true">
					<template #prefix>
						<Settings class="h-4 w-4" />
					</template>
					{{ __("Setup") }}
				</Button>
			</template>
		</BHeader>

		<!-- data-area tints every descendant that opts into the --area-* properties. -->
		<div :data-area="area.key" class="space-y-4">
			<AreaSummaryRow v-if="area.summary && isDashboard" :items="summaryItems"
				:loading="!!area.summary.resource?.loading" />

			<LifecycleDashboard v-if="area.key === 'lifecycle' && isDashboard" :dashboard="area.dashboard" />
			<TrainingDashboard v-if="area.key === 'training' && isDashboard" />
			<AreaDashboard v-if="area.dashboard && area.key !== 'lifecycle' && area.key !== 'training' && isDashboard"
				:dashboard="area.dashboard" />

			<!-- Tab bar (router-driven, deep-linkable) -->
			<nav v-if="!isDashboard" class="flex gap-1 overflow-x-auto border-b border-outline-gray-2"
				:aria-label="area.label">
				<router-link v-for="tab in tabs" :key="tab.name"
					:to="{ name: area.routeName, params: { tab: tab.name } }"
					:aria-current="activeTab && activeTab.name === tab.name ? 'page' : undefined"
					class="whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:class="activeTab && activeTab.name === tab.name
						? 'border-[var(--area-ink,theme(colors.ink.gray.9))] text-[var(--area-ink,theme(colors.ink.gray.9))]'
						: 'border-transparent text-ink-gray-5 hover:text-ink-gray-8'
						">
					{{ tab.label }}
				</router-link>
			</nav>

			<!-- Active tab content -->
			<component v-if="!isDashboard && activeTab" :is="activeTab.component || ResourceListTab"
				:config="activeTab.config" v-bind="activeTab.props || {}" />
		</div>

		<SetupDialog v-if="area.setup" v-model="showSetup" :setup="area.setup" />

		<!-- Bespoke tool dialogs (desk-handoff tools open via href, no mount). -->
		<template v-for="tool in tools" :key="tool.key">
			<component :is="tool.dialog" v-if="tool.dialog" v-model="toolOpen[tool.key]"
				@submitted="area.summary?.resource?.reload?.()" />
		</template>
	</BPage>
</template>
