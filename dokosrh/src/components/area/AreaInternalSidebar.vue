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
  <div class="flex min-h-0 min-w-0 flex-1 flex-col gap-4 overflow-hidden md:flex-row">
    <!-- Central content: KPI row + dashboard (no tab) or active tab -->
    <div class="order-2 flex min-h-0 min-w-0 flex-1 flex-col space-y-4 overflow-auto md:order-1">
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
      class="order-1 w-full shrink-0 overflow-x-auto overflow-y-hidden border-b border-outline-gray-2 py-2 md:order-2 md:w-60 md:overflow-auto md:border-b-0 md:border-l md:py-3"
      :aria-label="area.label"
    >
      <div class="flex min-w-max flex-row gap-2 p-1 md:min-w-0 md:flex-col md:gap-5">
        <router-link
          v-for="tab in tabs"
          :key="tab.name"
          :to="{ name: area.routeName, params: { tab: tab.name } }"
          class="relative flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-2.5 text-base text-ink-gray-5 duration-300 ease-in-out hover:text-ink-gray-9 md:px-2.5"
          :class="isActive(tab) && 'text-ink-gray-9'"
        >
          <span
            v-if="isActive(tab)"
            class="absolute bottom-0 start-0 h-[2px] w-full rounded-full bg-surface-gray-10 md:bottom-auto md:start-auto md:end-0 md:top-0 md:h-full md:w-[2px]"
          />
          <Icon v-if="tab.icon" :name="tab.icon" class="size-4" />
          {{ tab.label }}
        </router-link>
      </div>
    </nav>
  </div>
</template>