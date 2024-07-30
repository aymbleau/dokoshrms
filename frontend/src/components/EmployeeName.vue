<script setup>
import { getEmployeeInfo } from '../data/employees'

defineProps({ id: String })
</script>

<template>
  <span>
    {{ getEmployeeInfo(id)?.employee_name || id }}
  </span>
</template>
