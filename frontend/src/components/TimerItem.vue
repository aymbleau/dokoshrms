<template>
  <router-link :to="{ name: 'TimesheetDetailView', params: { id: item.timerId } }">
    <div class="p-3.5 items-center justify-between cursor-pointer gap-1 bg-green-200 border-solid border-green-600 rounded ">
      <div class="flex justify-between items-center">
        <div class="font-semibold text-lg text-gray-800 truncate">
          <span v-if="item.activity_type">{{ item.activity_type }}</span>
          <span v-else class="italic">{{ __("Timer") }}</span>
        </div>
        <div class="flex items-center space-x-2">
          <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
        </div>
      </div>
      <div class="flex flex-row gap-5 h-8 justify-between py-px mt-3">
        <div class="flex flex-col">
          <span class="whitespace-nowrap text-xs font-normal truncate">
            <EmployeeName :id="item.employee" />
          </span>
          <div class="flex flex-col text-sm truncate">{{ item.project }}</div>
      </div>
        <span class=" tabular-nums text-right whitespace-nowrap justify-end text-xs content-end">
          {{ progressRate }}
        </span>
      </div>
    </div>
  </router-link>
</template>

<script setup>
import { useRafFn } from '@vueuse/core';
import { FeatherIcon } from 'frappe-ui';
import { ref, defineProps, onActivated, onDeactivated } from 'vue';
import EmployeeName from '../components/EmployeeName.vue';

const props = defineProps({
  item: {
    type: Object,
    required: true
  }
});

const progressRate = ref("");

const { pause, resume } = useRafFn(() => {
  const now = Date.now();
  const fromTime = new Date(props.item.from_time).getTime();
  const elapsed = now - fromTime;
  const seconds = Math.floor(elapsed / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);

  const timeString = [
    hours && `${hours}h`,
    (hours || minutes) && `${minutes % 60}m`,
    (true) && `${seconds % 60}s`,
  ].filter(Boolean).join(" ")

  progressRate.value = timeString;
})

onActivated(() => resume())
onDeactivated(() => pause())
</script>