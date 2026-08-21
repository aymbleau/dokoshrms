<script setup>
import AreaPage from "@/components/area/AreaPage.vue";
import { managerArea } from "@/data/areas/manager";
</script>

<template>
    <AreaPage :area="managerArea" />
</template>