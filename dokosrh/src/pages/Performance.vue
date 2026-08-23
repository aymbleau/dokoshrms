<script setup>
// Performance area page. Behaviour from the performanceArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { performanceArea } from "@/data/areas/performance";
</script>

<template>
	<AreaPage :area="performanceArea" />
</template>
