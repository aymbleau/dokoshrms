<template>
  <router-link :to="{  name: 'ScanFormView', query: { qrResult: JSON.stringify(item) } }">
      <div class="p-3.5 items-center justify-between cursor-pointer gap-1 bg-green-200 border-solid border-green-600 rounded ">
        <div class="flex justify-between items-center">
          <div class="font-semibold text-lg text-gray-800">{{ item.activity_type }}</div>
          <div class="flex items-center space-x-2">
              <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
            </div>
          </div>
          <div class="flex flex-row gap-5 h-8 justify-between">
              <div class="text-sm content-end">{{ item.project }}:</div>
              <span class="whitespace-nowrap justify-end text-xs font-normal text-gray-500 content-end">
                {{ item.from_time }}
              </span>
            </div>
      </div>
  </router-link>
</template>
  
  <script setup>
  import { FeatherIcon } from 'frappe-ui';
  import { useRouter } from "vue-router";

  // const router = useRouter();
  // router.push({ name: 'ScanFormView', query: { qrResult: item } })
  
  const props = defineProps({
    item: {
      type: Object,
      required: true
    }
  });
  </script>
  