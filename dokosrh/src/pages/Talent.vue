<script setup>
// Career & Succession area page. Behaviour from the talentArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { talentArea } from "@/data/areas/talent";
</script>

<template>
	<AreaPage :area="talentArea" />
</template>
