<script setup>
import { ref, computed } from "vue";
import { Tabs } from "frappe-ui";
import { BHeader } from "dokos-ui";
import { configCategories } from "@/data/config";
import ConfigPanel from "@/components/config/ConfigPanel.vue";

const activeTab = ref(0);

const tabs = configCategories.map((c) => ({ label: c.label, icon: c.icon }));
const currentCategory = computed(() => configCategories[activeTab.value]);
</script>

<template>
  <BPage>
    <BHeader :title="__('Configuration RH')" />

    <div class="flex flex-1 overflow-hidden">
      <!-- Vertical category navigation, on the right -->
      <Tabs
        v-model="activeTab"
        :tabs="tabs"
        vertical
        class="tabs-right flex-1"
      >
        <template #tab-panel>
          <div class="flex flex-col flex-1 overflow-hidden">
            <div class="flex-1 overflow-auto p-6">
              <ConfigPanel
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
</style>