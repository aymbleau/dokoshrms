<template>
  <ion-page>
    <ion-content :fullscreen="true">
      <div class="header-container bg-white shadow-sm py-4 px-3 sticky top-0 z-[1000]">
        <Button variant="ghost" class="!pl-0 hover:bg-white" @click="router.back()">
          <FeatherIcon name="chevron-left" class="h-5 w-5" />
        </Button>
        <h2 class="text-xl font-semibold text-gray-900 ml-4">

        </h2>
      </div>
      <form @submit.prevent="() => { }" class="p-4">
        <div v-for="df in formFields" :key="df.fieldname" class="mb-4">
          <FormField :fieldname="df.fieldname" :fieldtype="df.fieldtype" v-bind="df"
            v-model="timeLogData[df.fieldname]" :read-only="isDocReadOnly" />
        </div>

        <ErrorMessage :message="submitError" class="my-2" />
    
        <div class="flex flex-row-reverse gap-3">
          <Button v-if="!isDocReadOnly" class="w-full rounded py-5" @click="submitForm()" variant="solid" :loading="loading" type="submit" icon-right="check">
            {{ isAPendingTimer ? __("OK") : __("Save") }}
          </Button>
          <Button v-if="isAPendingTimer && !isDocReadOnly" class="w-full rounded py-5" @click="closeTimer()" variant="solid" :loading="loading" icon-left="check-square">
            {{ __("Close", null, "HRMS Scan") }}
          </Button>
          <Button v-if="!isAPendingTimer && !isDocReadOnly" class="w-full rounded py-5 " @click="startAsTimer()" variant="solid" :loading="loading" icon-left="clock">
            {{ __("Start a timer"), null, "HRMS Timer Scan" }}
          </Button>
        </div>
      </form>
    </ion-content>
  </ion-page>
</template>

<script setup>
import { ref, watch, onMounted, computed } from 'vue'
import { IonPage, IonContent } from "@ionic/vue"
import { ErrorMessage, frappeRequest, FeatherIcon, Button } from "frappe-ui"
import FormField from '../../components/FormField.vue';
import { useRouter } from 'vue-router';
import { ISOLocaleString, upsertTimeLog, getTimeLog, isTimer, isReadOnly } from './timerStore';
const router = useRouter();

const formFields = ref([]);

const props = defineProps({
  id: {
    type: String,
    default: "",
  },
});

const timeLogData = ref({
  activity_type: '',
  from_time: ISOLocaleString(new Date()),
  to_time: ISOLocaleString(new Date()),
  project: '',
});

onMounted(async () => {
  try {
    const response = await frappeRequest({
      method: 'GET',
      url: 'hrms.api.get_doctype_fields',
      params: { doctype: "Timesheet Detail" }
    });
     const tsFields = await frappeRequest({
      method: 'GET',
      url: 'hrms.api.get_doctype_fields',
      params: { doctype: "Timesheet" }
    })
    const employeeField = tsFields.find(df => df.fieldname == "employee")
    const fields = [
      employeeField,
      ...response,
    ]
    
    formFields.value = applyFilters(getFilteredFields(fields)) ;
    console.log('Filtered Form Fields:', formFields.value);
  } catch (error) {
    console.error('Error no Timesheets :', error);
  }
});

watch(
  () => props.id,
  async (id) => {
    if (!id) {
      return
    }
    const data = await getTimeLog(id)
    console.log('Loaded from ID', id, data)
    populateFormWithQRData(data);
  },
  { immediate: true },
)

function populateFormWithQRData(data) {
  if (!data) {
    throw new Error("expected data")
  }
  timeLogData.value = {
    ...data,
    activity_type: data.activity_type || '',
    from_time: data.from_time ?? ISOLocaleString(new Date()),
    to_time: data.to_time ?? ISOLocaleString(new Date()),
    hours: data.hours || 0,
    project: data.project || '',
  };
}

const computeHours = () => {

  const fromDate = new Date(timeLogData.value.from_time);
  const toDate = new Date(timeLogData.value.to_time);

  if (isNaN(fromDate.getTime()) || isNaN(toDate.getTime())) {
    return 0;
  }

  const diffInMilliseconds = toDate - fromDate;
  return diffInMilliseconds / (1000 * 60 * 60);
};

watch(
  [() => timeLogData.value.from_time, () => timeLogData.value.to_time],
  () => {
    timeLogData.value.hours = computeHours();
  },
  { immediate: true }
);

const loading = ref(false);
const submitError = ref('');
const successMessage = ref('');

function getFilteredFields(fields) {
  const excludeFields = [
    "naming_series",
    "task",
    "expected_hours",
    "description",
    "completed",
    "project_name",
    "sales_invoice",
    "base_billing_rate",
    "base_billing_amount",
    "base_costing_rate",
    "base_costing_amount",
    "costing_amount",
    "billing_amount",
    "billing_hours",
    "billing_rate",
    "costing_rate",
    "hours"
  ];

  return fields
    .filter((field) => !excludeFields.includes(field.fieldname))
    .filter((field) => !field.fieldtype.match(/Break/));
}

function applyFilters(fields) {
  return fields;
}

async function submitForm() {
  try {
    upsertTimeLog(timeLogData.value)
    router.back()
  } catch (error) {
    submitError.value = error.message || 'An error occurred during form submission.';
  } finally {
    loading.value = false;
  }
}

const isAPendingTimer = computed(() => {
  return isTimer(timeLogData.value)
})

function startAsTimer() {
  timeLogData.value.to_time = ""
  console.log(timeLogData.value)
  submitForm()
}
function closeTimer() {
  timeLogData.value.to_time = ISOLocaleString(new Date())
  console.log(timeLogData.value)
  submitForm()
}

const isDocReadOnly = computed(() => {
  return isReadOnly(timeLogData.value);
  
})
</script>
