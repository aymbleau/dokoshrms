<script setup>
import AppKpiCard from "@/components/cards/AppKpiCard.vue";
import AppKpiGrid from "@/components/cards/AppKpiGrid.vue";

defineProps({
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
});
</script>

<template>
  <AppKpiGrid v-if="items.length" cols="base-2 sm-3 lg-5" gap="3">
    <AppKpiCard
      v-for="item in items"
      :key="item.key"
      variant="bordered"
      :label="item.label"
      :value="item.value"
      :icon="item.icon"
      :description="item.description"
      :trend="item.trend"
      :route="item.route"
      :loading="loading"
    />
  </AppKpiGrid>
</template>