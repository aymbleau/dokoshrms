<script setup>
// Skills area page. Behaviour from the skillsArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { skillsArea } from "@/data/areas/skills";
</script>

<template>
	<AreaPage :area="skillsArea" />
</template>
