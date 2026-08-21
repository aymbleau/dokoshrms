<script setup>
// Expenses area page (HR admin). Behaviour from the expensesArea config.
import AreaPage from "@/components/area/AreaPage.vue";
import { expensesArea } from "@/data/areas/expenses";
</script>

<template>
	<AreaPage :area="expensesArea" />
</template>
