<script setup>
// The shell for an HR functional area (Recruitment, Leaves, …). Driven entirely by
// a per-area config object: a header with summary number-cards and a Setup gear, a
// router-driven tab bar, and the active tab's content.
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Dropdown, Tabs, TabList, TabTrigger } from "frappe-ui";
import { Settings } from "lucide-vue-next";

import AppIcon from "@/components/AppIcon.vue";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import ResourceListTab from "@/components/area/ResourceListTab.vue";
import SetupDialog from "@/components/area/SetupDialog.vue";
import AreaDashboard from "@/components/area/AreaDashboard.vue";
import LifecycleDashboard from "@/components/lifecycle/LifecycleDashboard.vue";
import TrainingDashboard from "@/components/training/TrainingDashboard.vue";
import PerformanceDashboard from "@/components/performance/PerformanceDashboard.vue";
import AreaInternalSidebar from "@/components/area/AreaInternalSidebar.vue";
import HRDashboard from "@/components/dashboard/HRDashboard.vue";

const props = defineProps({
	area: { type: Object, required: true },
	embedded: { type: Boolean, default: false },
});

const route = useRoute();
const router = useRouter();

const isDashboard = computed(() => !route.params.tab);

const tabs = computed(() => props.area.tabs || []);

// Back target for tab pages. Areas whose root route requires a `tab` param
// (e.g. /people/:tab) have no reachable dashboard, so we return to their
// default tab instead, keeping the back link always resolvable. Areas with an
// optional tab (e.g. /skills/:tab?) return to their dashboard.
const areaRoute = computed(() =>
	router.getRoutes().find((r) => r.name === props.area.routeName),
);

const backTo = computed(() => {
	if (props.embedded || (props.area.key === "hr" && isDashboard.value)) return null;
	const parent = props.area.backTo || { name: "HR" };
	if (isDashboard.value) return parent;

	const tab = tabs.value[0]?.name;
	if (tab && route.params.tab && route.params.tab !== tab) {
		return { name: props.area.routeName, params: { tab } };
	}

	const requiresTab =
		areaRoute.value?.path.includes(":tab") &&
		!areaRoute.value.path.includes(":tab?");
	if (requiresTab && tab && route.params.tab !== tab) {
		return { name: props.area.routeName, params: { tab } };
	}
	return parent;
});

const activeTab = computed(
	() => tabs.value.find((t) => t.name === route.params.tab) || tabs.value[0],
);

const areaLabel = computed(() => props.area.label || props.area.header?.eyebrow);
const breadcrumbs = computed(() => {
	if (props.embedded) return [];
	const parent = props.area.backTo || { name: "HR" };
	const parentLabel = parent.name === "Home" ? __("My Space") : __("HR");
	const items = [];
	if (props.area.key !== "hr") items.push({ label: parentLabel, route: parent });

	const requiresTab =
		areaRoute.value?.path.includes(":tab") &&
		!areaRoute.value.path.includes(":tab?");
	const areaRouteTarget = requiresTab
		? { name: props.area.routeName, params: { tab: tabs.value[0]?.name } }
		: { name: props.area.routeName };
	const hasSeparateTab =
		!!route.params.tab &&
		(route.params.tab !== tabs.value[0]?.name || props.area.key === "performance");

	items.push(
		hasSeparateTab
			? { label: areaLabel.value, route: areaRouteTarget }
			: { label: isDashboard.value ? areaLabel.value : activeTab.value?.label || areaLabel.value },
	);
	if (hasSeparateTab) items.push({ label: activeTab.value?.label || areaLabel.value });
	return items;
});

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

function widgetItems(widgets, data) {
	return (widgets || []).map((w) => ({
		key: w.key,
		label: w.label,
		value: data[w.key],
		icon: w.icon,
		description: w.description,
		trend: w.trend,
		variant: w.variant,
		route: w.route,
	}));
}

// Supports three KPI models driven by `summary.mode`:
//   "area"   (default) — every widget in `summary.widgets` is shown at all times.
//   "tab"    — only the widgets for the active tab (`summary.tabs[tab]`) are shown.
//   "hybrid" — `summary.common` is always shown, plus the active tab's widgets.
const summaryItems = computed(() => {
	const summary = props.area.summary;

	if (!summary) return [];

	const data = summary.resource?.data || {};
	const mode = summary.mode || "area";

	if (mode === "tab" || mode === "hybrid") {
		const tabWidgets = (summary.tabs && summary.tabs[route.params.tab]) || [];
		const items = mode === "hybrid" ? widgetItems(summary.common, data) : [];
		return [...items, ...widgetItems(tabWidgets, data)];
	}

	return widgetItems(summary.widgets, data);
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
<!-- Title -->
	<BHeader :title="area.label || area.header?.eyebrow">
		<template #title>
			<div class="flex min-w-0 items-center gap-2">
				<AppBackButton v-if="backTo" :to="backTo" />
				<AppBreadcrumbs :items="breadcrumbs" />
			</div>
		</template>

		<div class="flex items-center flex-wrap gap-2">
				<Button
					v-for="action in area.header?.actions || []"
					:key="action.key"
					:appearance="action.primary ? 'solid' : 'minimal'"
					@click="action.key === 'refresh' ? refreshSummary() : handleHeaderAction(action)"
				>
					<template #prefix>
						<AppIcon v-if="action.icon" :name="action.icon" class="h-4 w-4" />
					</template>

					{{ action.label }}
				</Button>

				<Dropdown
					v-if="tools.length"
					:options="toolOptions"
					:button="{ label: __('Tools'), iconRight: 'chevron-down', size: 'md' }"
				/>

				<Button
					v-if="area.setup"
					variant="subtle"
					@click="showSetup = true"
				>
					<template #prefix><Settings class="h-4 w-4" /></template>
					{{ __("Setup") }}
				</Button>
			</div>
		</BHeader>

		<!-- Internal sidebar layout (right-side tab navigation + KPIs) -->
		<template v-if="area.layout === 'internal-sidebar'">
			<AreaInternalSidebar
				:area="area"
				:summary-items="summaryItems"
				:loading="summaryLoading"
				@submitted="refreshSummary"
			>
				<LifecycleDashboard
					v-if="area.key === 'lifecycle' && isDashboard"
					:dashboard="area.dashboard"
				/>
				<TrainingDashboard v-if="area.key === 'training' && isDashboard" />
				<PerformanceDashboard v-if="area.key === 'performance' && isDashboard" />
			</AreaInternalSidebar>
		</template>

			<!-- Area content for layouts without an internal sidebar -->
		<template v-else>
			<div :data-area="area.key" class="space-y-4">
				<!-- Dashboard -->
				<LifecycleDashboard
					v-if="area.key === 'lifecycle' && isDashboard"
					:dashboard="area.dashboard"
				/>

				<TrainingDashboard v-if="area.key === 'training' && isDashboard" />
				<PerformanceDashboard v-if="area.key === 'performance' && isDashboard" />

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

				<!-- Tab bar (never for internal-sidebar layouts: those navigate
				     exclusively through the right-side sidebar) -->
				<Tabs
					v-if="!isDashboard && area.layout !== 'internal-sidebar'"
					:aria-label="area.label"
					class="min-w-0 overflow-x-auto border-b border-outline-gray-2"
				>
					<TabList variant="underline">
						<TabTrigger
							v-for="tab in tabs"
							:key="tab.name"
							:value="tab.name"
							:label="tab.label"
							:route="{ name: area.routeName, params: { tab: tab.name } }"
						/>
					</TabList>
				</Tabs>

				<!-- Active tab content -->
				<component
					v-if="!isDashboard && activeTab"
					:is="activeTab.component || ResourceListTab"
					:config="activeTab.config"
					v-bind="activeTab.props || {}"
					@submitted="refreshSummary"
				/>
			</div>
		</template>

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
