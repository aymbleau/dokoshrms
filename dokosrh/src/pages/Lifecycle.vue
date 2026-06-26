<script setup>
// Lifecycle (Tenure) area page. Behaviour from the lifecycleArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { lifecycleArea } from "@/data/areas/lifecycle";
</script>

<template>
	<AreaPage :area="lifecycleArea" />
</template>
