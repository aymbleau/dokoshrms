<script setup>
// Shift & Attendance area page (HR admin). Behaviour from the attendanceArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { attendanceArea } from "@/data/areas/attendance";
</script>

<template>
	<AreaPage :area="attendanceArea" />
</template>
