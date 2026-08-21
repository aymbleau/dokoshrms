<script setup>
// Recruitment area page — the reference area validating the AreaPage kit.
// All behaviour comes from the recruitmentArea config; this page is just the mount.
import AreaPage from "@/components/area/AreaPage.vue";
import { recruitmentArea } from "@/data/areas/recruitment";
</script>

<template>
	<AreaPage :area="recruitmentArea" />
</template>
