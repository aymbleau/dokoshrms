<template>
    <div>
      <h2>Timesheet Detail View</h2>
 <pre>{{ timesheet }}</pre>
    </div>
  </template>
  
  <script setup>
  import { defineProps } from 'vue';
  
  const props = defineProps({
    timesheet: {
      type: Object,
      required: true
    }
  });
  </script>