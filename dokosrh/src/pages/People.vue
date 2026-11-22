<script setup>
// People (HR Setup) area page. Behaviour from the peopleArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { peopleArea } from "@/data/areas/people";
</script>

<template>
	<AreaPage :area="peopleArea" />
</template>
