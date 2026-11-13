<script setup>
import { ref, computed } from "vue";
import { Tabs } from "frappe-ui";
import { BHeader } from "dokos-ui";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import { configCategories } from "@/data/config";
import ConfigPanel from "@/components/config/ConfigPanel.vue";

const activeTab = ref(configCategories[0]?.key || "");

const tabs = configCategories.map((category) => ({
	value: category.key,
	label: category.label,
	icon: category.icon,
}));
const currentCategory = computed(
	() => configCategories.find((category) => category.key === activeTab.value) || configCategories[0],
);
</script>

<template>
  <BPage>
    <BHeader :title="__('Configuration RH')">
      <template #title>
        <div class="flex items-center gap-2">
          <AppBackButton :to="{ name: 'HR' }" />
          <AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Configuration RH') }]" />
        </div>
      </template>
    </BHeader>

    <div class="flex min-h-0 flex-1 overflow-hidden">
      <Tabs
        v-model="activeTab"
        :tabs="tabs"
        vertical
        variant="ghost"
        class="tabs-right min-h-0 flex-1"
      >
        <template #tab-panel="{ tab }">
          <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
            <div class="flex-1 overflow-auto p-6">
              <ConfigPanel
                v-if="currentCategory && tab.value === currentCategory.key"
                :title="currentCategory.title"
                :description="currentCategory.description"
                :sections="currentCategory.sections"
              />
            </div>
          </div>
        </template>
      </Tabs>
    </div>
  </BPage>
</template>

<style scoped>
.tabs-right[data-orientation="vertical"] {
  flex-direction: row-reverse !important;
}

.tabs-right :deep([role="tabpanel"][data-state="inactive"]) {
  display: none !important;
}

.tabs-right :deep([role="tabpanel"][data-state="active"]) {
  flex: 1 1 0%;
  min-width: 0;
}

@media (max-width: 767px) {
	.tabs-right[data-orientation="vertical"] {
		flex-direction: column !important;
	}

	.tabs-right :deep([role="tablist"]) {
		flex-direction: row !important;
		max-width: 100%;
		overflow-x: auto;
		overscroll-behavior-x: contain;
	}

	.tabs-right :deep([role="tabpanel"][data-state="active"]) {
		min-height: 0;
	}
}
</style>
