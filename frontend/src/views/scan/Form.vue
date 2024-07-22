<template>
	<ion-page>
		<ion-content :fullscreen="true">
			<FormView
				v-if="formFields.data"
				doctype="Timesheet Detail"
				v-model="timeLogData"
				:fields="formFields.data"
				:id="props.id"
				:showFormButton="false"
			>
				<template #formButton>
					<ErrorMessage :message="submitError" class="mt-2" />
					<Button
						class="w-full rounded py-5 text-base disabled:bg-gray-700 disabled:text-white"
						@click="submitForm"
						variant="solid"
						:loading="loading"
					>
						{{ __("Submit") }}
					</Button>
					<SuccessMessage v-if="successMessage" :message="successMessage" class="mt-2" />
				</template>
			</FormView>
		</ion-content>
	</ion-page>
</template>

  <script setup>
  import { ref, inject, watch, computed, onMounted } from 'vue'
  import { IonPage, IonContent } from "@ionic/vue"
  import { createListResource, createResource, frappeRequest } from "frappe-ui"
  import FormView from "@/components/FormView.vue"
  import { useRoute } from 'vue-router';

  const route = useRoute();
  const qrResult = ref({});
  
  const formFields = createResource({
	url: "hrms.api.get_doctype_fields",
	params: { doctype: "Timesheet Detail" },
	parent: "Timesheet",
	transform(fields) {
	  return applyFilters(getFilteredFields(fields));
	},
  });
  formFields.reload();
  
  const props = defineProps({
	id: {
	  type: String,
	  required: true,
	},
	timeLog: {
		type: Object,
		required: false,
	},
  });

  const employee = inject("$employee");
  
  const timeLogData = ref({
	activity_type: '',
	from_time: new Date().toISOString(),
	hours: 0,
	project: '',
  });

  onMounted(async () => {
  try { 

    if (route.query.qrResult) {
    qrResult.value = JSON.parse(decodeURIComponent(route.query.qrResult))

    populateFormWithQRData(qrResult.value)
    }
   else {
      console.warn('No timesheet found.');
    }
  } catch (error) {
    console.error('Error no Timesheets :', error);
  }
});

function populateFormWithQRData(data) {


  if (typeof data !== 'object' || data === null) {
    console.error('Invalid data format:', data);
    return;
  }

  timeLogData.value = {
    ...timeLogData.value,
    activity_type: data.activity_type || '',
    from_time: data.from_time || new Date().toISOString(),
    hours: data.hours || 0,
    project: data.project || '',
  };
}

const computedToTime = computed(() => {
  const fromDate = new Date(timeLogData.value.from_time)
  fromDate.setHours(fromDate.getHours() + Number(timeLogData.value.hours))
  return fromDate.toISOString()
})

watch(() => timeLogData.value.hours, () => {
  timeLogData.value.to_time = computedToTime.value;
});
  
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
	  "billing_hours",
	  "billing_rate",
	  "costing_rate",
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
    const d = new Date(date);
    return d.toISOString().slice(0, 19).replace('T', ' ');
};


  async function submitForm() {
  try {
    submitError.value = '';
    loading.value = true;
	successMessage.value = '';

    timeLogData.value.doctype = "Timesheet Detail";
    timeLogData.value.employee ??= employee.data.name;
	timeLogData.value.hours = Number(timeLogData.value.hours);

    if (!timeLogData.value.hours || !timeLogData.value.activity_type) {
      throw new Error("Hours and Activity Type are required.");
    }

	  timeLogData.value.from_time = formatDateForMySQL(timeLogData.value.from_time);
    timeLogData.value.to_time = formatDateForMySQL(timeLogData.value.to_time);

    const method = 'erpnext.projects.doctype.timesheet.timesheet.add_time_log';

	const requestData = JSON.stringify(timeLogData.value);

    const result = await frappeRequest({
      method: 'POST',
      url: '/api/method/' + method,
      params: { values: requestData },
    });

	successMessage.value = "Submission successful!";
    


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
  