<script setup>
import { computed } from "vue";

const props = defineProps({
  cols: {
    type: String,
    default: "base-2 sm-3 lg-5",
    validator: (v) => [
      "base-1 sm-2 lg-3",
      "base-1 sm-2 lg-4",
      "base-1 sm-3 lg-3",
      "base-2 sm-3 lg-4",
      "base-2 sm-3 lg-5",
      "base-2 sm-4 lg-5",
      "base-2 sm-4 lg-6",
      "base-3 sm-4 lg-6",
      "base-3",
    ].includes(v),
  },
  gap: { type: [Number, String], default: 3 },
});

const gridClasses = computed(() => {
  const map = {
    "base-1 sm-2 lg-3": "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3",
    "base-1 sm-2 lg-4": "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
    "base-1 sm-3 lg-3": "grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-3",
    "base-2 sm-3 lg-4": "grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4",
    "base-2 sm-3 lg-5": "grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5",
    "base-2 sm-4 lg-5": "grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5",
    "base-2 sm-4 lg-6": "grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6",
    "base-3 sm-4 lg-6": "grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-6",
    "base-3": "grid grid-cols-3",
  };
  return map[props.cols] || "grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5";
});

const gapClass = computed(() => `gap-${props.gap}`);
</script>

<template>
  <!-- tailwind-scan: grid grid-cols-1 grid-cols-2 grid-cols-3 grid-cols-4 grid-cols-5 grid-cols-6 sm:grid-cols-2 sm:grid-cols-3 sm:grid-cols-4 lg:grid-cols-3 lg:grid-cols-4 lg:grid-cols-5 lg:grid-cols-6 -->
  <div :class="[gridClasses, gapClass]">
    <slot />
  </div>
</template>