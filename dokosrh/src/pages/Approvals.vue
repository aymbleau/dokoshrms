<script setup>
// "Mes validations" — an AreaPage over the approvals dataset: right-sidebar
// tabs (all / expenses / leaves) over one server-scoped inbox + authorised
// history (see data/approvals.js and data/areas/approvals.js).
import AreaPage from "@/components/area/AreaPage.vue";
import { approvalsArea } from "@/data/areas/approvals";
</script>

<template>
	<AreaPage :area="approvalsArea" />
</template>
