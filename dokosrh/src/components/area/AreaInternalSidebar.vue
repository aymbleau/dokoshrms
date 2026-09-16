<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { Icon } from "frappe-ui";
import ResourceListTab from "@/components/area/ResourceListTab.vue";
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";

const props = defineProps({
  area: { type: Object, required: true },
  summaryItems: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
});

const emit = defineEmits(["submitted"]);

const route = useRoute();

const tabs = computed(() => props.area.tabs || []);

const activeTab = computed(
  () => tabs.value.find((t) => t.name === route.params.tab) || null,
);

function isActive(tab) {
  return activeTab.value && activeTab.value.name === tab.name;
}
</script>

<template>
  <div class="flex min-h-0 flex-1 overflow-hidden gap-4">
    <!-- Central content: KPI row + dashboard (no tab) or active tab -->
    <div class="flex min-w-0 flex-1 flex-col overflow-auto space-y-4">
      <AreaSummaryRow v-if="summaryItems.length" :items="summaryItems" :loading="loading" />

      <slot v-if="!activeTab" />

      <component
        v-else
        :is="activeTab.component || ResourceListTab"
        :config="activeTab.config"
        v-bind="activeTab.props || {}"
        @submitted="emit('submitted')"
      />
    </div>

    <!-- Internal tab navigation on the right -->
    <nav
      class="w-60 shrink-0 overflow-auto border-l border-outline-gray-2 py-3"
      :aria-label="area.label"
    >
      <div class="flex flex-col gap-5 p-1">
        <router-link
          v-for="tab in tabs"
          :key="tab.name"
          :to="{ name: area.routeName, params: { tab: tab.name } }"
          class="relative flex items-center gap-1.5 rounded-full px-2.5 py-2.5 text-base text-ink-gray-5 duration-300 ease-in-out hover:text-ink-gray-9"
          :class="isActive(tab) && 'text-ink-gray-9'"
        >
          <span
            v-if="isActive(tab)"
            class="absolute end-0 top-0 h-full w-[2px] rounded-full bg-surface-gray-10"
          />
          <Icon v-if="tab.icon" :name="tab.icon" class="size-4" />
          {{ tab.label }}
        </router-link>
      </div>
    </nav>
  </div>
</template>