<template>
    <router-link :to="{ name: 'timeSheetDetailView', params: { id: doc.name } }">
      <div class="p-3.5 items-center justify-between border-b cursor-pointer gap-1" :key="doc.name">
        <div class="timesheet-item">
          <div class="flex justify-between items-center">
            <div class="text-2xl"> {{ doc.owner }}</div>
            <div class="flex items-center space-x-2">
              <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
            </div>
          </div>
          
          <div class="flex flex-row gap-5 h-8 justify-between">
            <div class="text-sm content-end">{{ doc.name }}:</div>
            <span class="whitespace-nowrap justify-end text-xs font-normal text-gray-500 content-end">{{ doc.start_date }}</span>
          </div>
        </div> 
      </div>
    </router-link>
  </template>
  
  <script setup>
  import {  defineProps } from 'vue';
  import { FeatherIcon } from 'frappe-ui';

  
  // const statusMap = {
  //     Draft: "gray",
  //     Pending: "orange",
  //     Approved: "green",
  //     Cancelled: "red",
  //     Rejected: "red",
  // }
  
  
  const props = defineProps({
    doc: {
      type: Object,
      required: true
    },
  });
  
  </script>
  