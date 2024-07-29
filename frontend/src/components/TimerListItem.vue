<template>
  <router-link :to="{  name: 'TimesheetDetailView', params: { id: item.timerId } }">
      <div class="p-3.5 items-center justify-between cursor-pointer gap-1 bg-green-200 border-solid border-green-600 rounded ">
        <div class="flex justify-between items-center">
          <div class="font-semibold text-lg text-gray-800">{{ item.activity_type }}</div>
          <div class="flex items-center space-x-2">
              <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
            </div>
          </div>
          <div class="flex flex-row gap-5 h-8 justify-between">
              <div class="text-sm content-end">{{ progressRate }}:</div>
              <span class="whitespace-nowrap justify-end text-xs font-normal text-gray-500 content-end">
              {{ item.from_time }}
              </span>
            </div>
      </div>
  </router-link>
</template>
  
  <script setup>
  import { FeatherIcon } from 'frappe-ui';
  import { defineProps } from 'vue';
  import { ref, onUnmounted, computed } from 'vue'

  const props = defineProps({
    item: {
      type: Object,
      required: true
    }
  });

  const elapsed = ref(0);
const fromTime = new Date(props.item.from_time).getTime(); 
let handle;

const update = () => {
  const now = Date.now();
  elapsed.value = now - fromTime; 
  handle = requestAnimationFrame(update);
}

update(); 
const progressRate = computed(() => {
  const seconds = Math.floor(elapsed.value / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  return `${hours}h ${minutes % 60}m ${seconds % 60}s`;
});

onUnmounted(() => {
  cancelAnimationFrame(handle);
});
  </script>
  