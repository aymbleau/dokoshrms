<template>
    <Button @click="dialog = true" :variant="'solid'" >
        Submit
        </Button>
        <Dialog v-model="dialog">
        <template #body-title>
            <h3>Submit Timesheets</h3>
        </template>
        <template #body-content>
            <div class="timesheet-container flex flex-col gap-2">
                <label class="flex items-center gap-2 px-4 pb-2">
                    <input @click="toggleSelectAll" type="checkbox" variant="solid" class="rounded-sm h-5 w-5 !ring-transparent" />
                    {{ isAllSelected ? __('Deselect All') : __('Select All') }}
                </label>
                <template v-for="time_sheet in listTimeSheets.data" :key="time_sheet.name">
                    <div class="flex items-center gap-2 border p-4 rounded-md bg-gray-100">
                        <input class="rounded-sm h-5 w-5" type="checkbox" :id="`selected-${time_sheet.name}`" v-model="selection[time_sheet.name]" />
                        <label :for="`selected-${time_sheet.name}`" class="sr-only">
                            <EmployeeName :id="time_sheet.employee" />
                        </label>
                        <details class="grow">
                            <summary class="flex items-center">
                                <EmployeeName :id="time_sheet.employee" />
                                <FeatherIcon class="h-5 w-5 ml-auto" name="chevron-down" />
                            </summary>
                            <dl>
                                <div class="flex gap-1">
                                    <dt class="font-bold">ID</dt>
                                    <dd>{{ time_sheet.name }}</dd>
                                </div>
                            </dl>
                        </details>
                    </div>
                </template>
            </div>
        </template>
        <template #actions>
            <div class="flex flex-row-reverse">
                <Button @click="handleSubmit" variant="solid">
                    Submit
                </Button>
            </div>
        </template>
        </Dialog>
</template>


<script setup>
import { ref, reactive, computed, watch } from 'vue';
import { createListResource, Dialog, FeatherIcon } from 'frappe-ui';
import EmployeeName from './EmployeeName.vue';

const dialog = ref(false);
const selection = reactive({});

const listTimeSheets = createListResource ({
    auto: true,
    doctype: 'Timesheet',
    fields: ['*'],
    filters: {
       docstatus: '0'
    },
    orderBy: 'creation desc',
    start: 0,
});

const isAllSelected = computed(() => {
  return listTimeSheets.data.length > 0 && listTimeSheets.data.every(time_sheet => selection[time_sheet.name]);
});

const toggleSelectAll = () => {
  const newValue = !isAllSelected.value;
  listTimeSheets.data.forEach(time_sheet => {
    selection[time_sheet.name] = newValue;
  });
};

watch(() => listTimeSheets.data, (newList) => {
  newList.forEach(time_sheet => {
    if (!selection.hasOwnProperty(time_sheet.name)) {
      selection[time_sheet.name] = false;
    }
  });
});

const handleSubmit = () => {
  const selectedTimesheets = Object.keys(selection).filter(key => selection[key]);
  selectedTimesheets.forEach(timesheet => {
    console.log(`Timesheet selected: ${timesheet}`);
  });
};
</script>
<style scoped>

.timesheet-container {
    max-height: 300px; 
    overflow-y: auto; 
    padding-right: 8px; 
}
</style>