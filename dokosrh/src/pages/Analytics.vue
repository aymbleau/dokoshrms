<script setup>
// Analytics area page. Behaviour from the analyticsArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { analyticsArea } from "@/data/areas/analytics";
</script>

<template>
	<AreaPage :area="analyticsArea" />
</template>
