<script setup>
// Leaves area page (HR admin). Behaviour comes from the leavesArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { leavesArea } from "@/data/areas/leaves";
</script>

<template>
	<AreaPage :area="leavesArea" />
</template>
