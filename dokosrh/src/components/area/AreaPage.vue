<script setup>
// The shell for an HR functional area (Recruitment, Leaves, …). Driven entirely by
// a per-area config object: a header with summary number-cards and a Setup gear, a
// router-driven tab bar, and the active tab's content.
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Dropdown, FeatherIcon } from "frappe-ui";
import { Settings, Wrench } from "lucide-vue-next";

import ResourceListTab from "@/components/area/ResourceListTab.vue";
import SetupDialog from "@/components/area/SetupDialog.vue";
import AreaDashboard from "@/components/area/AreaDashboard.vue";
import LifecycleDashboard from "@/components/lifecycle/LifecycleDashboard.vue";
import TrainingDashboard from "@/components/training/TrainingDashboard.vue";
import AreaHeader from "@/components/area/AreaHeader.vue";
import HRDashboard from "@/components/dashboard/HRDashboard.vue";

const props = defineProps({
	area: { type: Object, required: true },
	embedded: { type: Boolean, default: false },
});

const route = useRoute();
const router = useRouter();

const isDashboard = computed(() => !route.params.tab);

const tabs = computed(() => props.area.tabs || []);

const activeTab = computed(
	() => tabs.value.find((t) => t.name === route.params.tab) || tabs.value[0],
);

const showSetup = ref(false);

// Optional area "Tools"
const tools = computed(() => props.area.tools || []);

const toolOpen = reactive({});

function runTool(tool) {
	if (tool.href) {
		window.open(tool.href, "_blank", "noopener");
		return;
	}

	if (tool.dialog) {
		toolOpen[tool.key] = true;
	}
}

const toolOptions = computed(() =>
	tools.value.map((t) => ({
		label: t.label,
		onClick: () => runTool(t),
	})),
);

// ---------------------------------------------------------
// SUMMARY / KPI
// ---------------------------------------------------------

const summaryItems = computed(() => {
	const summary = props.area.summary;

	if (!summary) return [];

	const data = summary.resource?.data || {};

	return (summary.widgets || []).map((w) => ({
		key: w.key,
		label: w.label,
		value: data[w.key],
		icon: w.icon,
		description: w.description,
		trend: w.trend,
		variant: w.variant,
		route: w.route,
	}));
});

const summaryLoading = computed(() => !!props.area.summary?.resource?.loading);

function refreshSummary() {
	props.area.summary?.resource?.reload?.();
}

onMounted(() => {
	props.area.summary?.resource?.fetch?.();
});

function handleHeaderAction(action) {
	if (!action) return;

	if (action.key === "new-request") {
		router.push({
			name: props.area.routeName,
			params: {
				tab: "requests",
			},
			query: {
				new: "1",
			},
		});

		return;
	}

	if (action.key === "new-opening") {
		router.push({
			name: "Recruitment",
			params: {
				tab: "openings",
			},
			query: {
				new: "1",
			},
		});
	}
}
</script>

<template>
	<component :is="embedded ? 'div' : 'BPage'">
		<!-- Title + back button + header actions -->
		<BHeader
			:title="area.label || area.header?.eyebrow"
			:back-to="!isDashboard ? { name: area.routeName } : null"
		>
			<div class="flex items-center flex-wrap gap-2">
				<Button
					v-for="action in area.header?.actions || []"
					:key="action.key"
					:appearance="action.primary ? 'solid' : 'minimal'"
					@click="action.key === 'refresh' ? refreshSummary() : handleHeaderAction(action)"
				>
					<template #prefix>
						<FeatherIcon v-if="action.icon" :name="action.icon" class="h-4 w-4" />
					</template>

					{{ action.label }}
				</Button>
			</div>
		</BHeader>

		<!-- Decorative hero card + KPI -->
		<AreaHeader
			:area="area"
			:summary-items="summaryItems"
			:loading="!!area.summary?.resource?.loading"
		/>

		<div :data-area="area.key" class="space-y-4">
			<!-- Dashboard -->
			<LifecycleDashboard
				v-if="area.key === 'lifecycle' && isDashboard"
				:dashboard="area.dashboard"
			/>

			<TrainingDashboard v-if="area.key === 'training' && isDashboard" />

			<HRDashboard v-if="area.key === 'hr' && isDashboard" />

			<AreaDashboard
				v-if="
					area.dashboard &&
					area.key !== 'lifecycle' &&
					area.key !== 'training' &&
					isDashboard
				"
				:dashboard="area.dashboard"
			/>

			<!-- Tab bar -->
			<nav
				v-if="!isDashboard"
				class="flex gap-1 overflow-x-auto border-b border-outline-gray-2"
				:aria-label="area.label"
			>
				<router-link
					v-for="tab in tabs"
					:key="tab.name"
					:to="{
						name: area.routeName,
						params: { tab: tab.name },
					}"
					:aria-current="activeTab && activeTab.name === tab.name ? 'page' : undefined"
					class="whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:class="
						activeTab && activeTab.name === tab.name
							? 'border-[var(--area-ink,theme(colors.ink.gray.9))] text-[var(--area-ink,theme(colors.ink.gray.9))]'
							: 'border-transparent text-ink-gray-5 hover:text-ink-gray-8'
					"
				>
					{{ tab.label }}
				</router-link>
			</nav>

			<!-- Active tab content -->
			<component
				v-if="!isDashboard && activeTab"
				:is="activeTab.component || ResourceListTab"
				:config="activeTab.config"
				v-bind="activeTab.props || {}"
				@submitted="refreshSummary"
			/>
		</div>

		<SetupDialog v-if="area.setup" v-model="showSetup" :setup="area.setup" />

		<!-- Bespoke tool dialogs -->
		<template v-for="tool in tools" :key="tool.key">
			<component
				:is="tool.dialog"
				v-if="tool.dialog"
				v-model="toolOpen[tool.key]"
				@submitted="refreshSummary"
			/>
		</template>
	</component>
</template>
