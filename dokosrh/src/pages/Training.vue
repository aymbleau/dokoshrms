<script setup>
// Training area page. Behaviour from the trainingArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { trainingArea } from "@/data/areas/training";
</script>

<template>
	<AreaPage :area="trainingArea" />
</template>
