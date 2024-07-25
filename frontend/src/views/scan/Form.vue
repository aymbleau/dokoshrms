<template>
	<ion-page>
		<ion-content :fullscreen="true">
			<div class="header-container bg-white shadow-sm py-4 px-3 sticky top-0 z-[1000]">
        <Button
        variant="ghost"
        class="!pl-0 hover:bg-white"
        @click="router.back()"
        >
        <FeatherIcon name="chevron-left" class="h-5 w-5" />
        </Button>
        <h2 class="text-xl font-semibold text-gray-900 ml-4">
          
        </h2>
      </div>
      <form @submit.prevent="submitForm" class="p-4">
				<div v-for="df in formFields.data" :key="df.fieldname" class="mb-4">
          
					<FormField :fieldname="df.fieldname" :fieldtype="df.fieldtype" v-bind="df" v-model="timeLogData[df.fieldname]" />
				</div>
					<ErrorMessage :message="submitError" class="mt-2" />
					<Button
						class="w-full rounded py-5 text-base disabled:bg-gray-700 disabled:text-white"
						@click="submitForm  && (showButton = false)"
						variant="solid"
						:loading="loading"
					>
						{{ __("Save") }}
					</Button>
			</form>
		</ion-content>
	</ion-page>
</template>

  <script setup>
  import { ref, inject, watch, onMounted } from 'vue'
  import { IonPage, IonContent } from "@ionic/vue"
  import { ErrorMessage, frappeRequest, FeatherIcon } from "frappe-ui"
  import FormField from '../../components/FormField.vue';
  import { useRouter } from 'vue-router';
import { ISOLocaleString, upsertTimeLog } from './timerStore';
  const router = useRouter();

  const formFields = ref({ data: [] });
  const showButton = ref(true);

  const props = defineProps({
	id: {
	  type: String,
	  required: true,
	},
	timeLog: {
		type: Object,
		required: false,
	},
  qrResult: {
		type: Object,
		required: false,
	},
  });

  const employee = inject("$employee");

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
    console.log('API Response:', response);

    formFields.value.data = applyFilters(getFilteredFields(response));
    console.log('Filtered Form Fields:', formFields.value.data);
  } catch (error) {
    console.error('Error no Timesheets :', error);
  }
});

watch (
  () => props.qrResult,
  (value) => {
    if (!value) {
      return
    }
    console.log('le resultat du props', value)
    populateFormWithQRData(value)
  },
  { immediate: true },
)

function populateFormWithQRData(data) {


  if (typeof data !== 'object' || data === null) {
    console.error('Invalid data format:', data);
    return;
  }

  timeLogData.value = {
    ...timeLogData.value,
    activity_type: data.activity_type || '',
    from_time: data.from_time || ISOLocaleString(new Date()),
    to_time: data.to_time || ISOLocaleString(new Date()),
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
	const excludeFields = ["naming_series"];
	const extraFields = [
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
  
	if (!props.id) excludeFields.push(...extraFields);
  
	return fields
	  .filter((field) => !excludeFields.includes(field.fieldname))
	  .filter((field) => !field.fieldtype.match(/Break/));
  }
  
  function applyFilters(fields) {
	return fields;
  }

  const formatDateForMySQL = (date) => {
  const dateFormat = date.slice(0, 19).replace('T', ' ');
  return dateFormat
};

  async function submitForm() {
  try {
    submitError.value = '';
    loading.value = true;
	successMessage.value = '';

   upsertTimeLog(timeLogData.value)
    
  } catch (error) {
    submitError.value = error.message || 'An error occurred during form submission.';
  } finally {
    loading.value = false;
  }
}
  
  function resetForm() {
	timeLogData.value = {
	  employee: employee.data.name,
	  from_time: new Date().toISOString(),
	  hours: 0,
	  project: '',
	  activity_type: ''
	};
  }
  </script>
  