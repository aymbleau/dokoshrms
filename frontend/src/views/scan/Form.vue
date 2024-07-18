<template>
	<ion-page>
		<ion-content :fullscreen="true">
			<FormView
				v-if="formFields.data"
				doctype="Timesheet"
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
  const qrResult = ref([''])
  
  const formFields = createResource({
	url: "hrms.api.get_doctype_fields",
	params: { doctype: "Timesheet Detail" },
	parent: "Timesheet",
	transform(fields) {
	  return applyFilters(getFilteredFields(fields));
	},
  });
  formFields.reload();

  const parentName = createListResource({
		auto: true,
		doctype: 'Timesheet',
		fields: ['name','status'],
		filters: {status: ['in', ['Draft', '0']]},
		orderBy: 'creation desc',
		start: 0,
		onError(error) {
        console.error('Erreur lors de la récupération des Timesheets :', error);
    },
    onSuccess(data) {
        console.log('Données récupérées :', data);
        if (data && Array.isArray(data) && data.length > 0) {
            selectedTimesheet.value = data[0].name;
        } else {
            console.warn('Aucun Timesheet trouvé.');
        }
    },
});
  let selectedTimesheet = ref('');
  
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

  onMounted(async () => {
  try { 

    if (parentName.data && Array.isArray(parentName.data) && parentName.data.length > 0) {
      selectedTimesheet.value = parentName.data[0].name;
    } 
    if (route.params.qrResult) {
            qrResult.value = JSON.parse(decodeURIComponent(route.params.qrResult));
            console.log('Données QR reçues et désérialisées :', qrResult.value);
            populateFormWithQRData(qrResult.value);
    } else {
      console.warn('Aucun Timesheet trouvé.');
    }
  } catch (error) {
    console.error('Erreur lors de la récupération des Timesheets :', error);
  }
});
  
  const employee = inject("$employee");
  
  const timeLogData = ref({
	activity_type: '',
	from_time: new Date().toISOString(),
	hours: 0,
	project: '',
  });

  watch(() => route.params.qrResult, (newVal) => {
    if (newVal) {
      const data = JSON.parse(decodeURIComponent(newVal));
        console.log('qrResult:', data)
        timeLogData.value.activity_type = data.activity_type || '';
        timeLogData.value.from_time = data.from_time || new Date().toISOString();
        timeLogData.value.hours = data.hours || 0;
        timeLogData.value.project = data.project || '';
    }
});

  function populateFormWithQRData(data) {
    timeLogData.value.activity_type = data.activity_type || '';
    timeLogData.value.from_time = data.from_time || new Date().toISOString();
    timeLogData.value.hours = data.hours || 0;
    timeLogData.value.project = data.project || '';
}

  const computedToTime = computed(() => {
  const fromDate = new Date(timeLogData.value.from_time);
  fromDate.setHours(fromDate.getHours() + Number(timeLogData.value.hours));
  return fromDate.toISOString();
});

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

	timeLogData.value.hours = Number(timeLogData.value.hours);

    if (!timeLogData.value.hours || !timeLogData.value.activity_type) {
      throw new Error("Hours and Activity Type are required.");
    }

    timeLogData.value.parenttype = "Timesheet";
    timeLogData.value.parent = selectedTimesheet.value;
    timeLogData.value.parentfield = "time_logs";


	timeLogData.value.from_time = formatDateForMySQL(timeLogData.value.from_time);
    timeLogData.value.to_time = formatDateForMySQL(timeLogData.value.to_time);

    const method = props.id ? 'erpnext.projects.doctype.timesheet.timesheet.update_time_log' : 'erpnext.projects.doctype.timesheet.timesheet.add_time_log';

    console.log('Données à envoyer :', timeLogData.value);

	const requestData = JSON.stringify(timeLogData.value);

	console.log('les donnée pour values:', requestData);
   

    const result = await frappeRequest({
      method: 'POST',
      url: '/api/method/' + method,
      params: { values: requestData },
    });

    console.log('Réponse du serveur :', result);

	successMessage.value = "Submission successful!";
    resetForm();


  } catch (error) {
    console.error('Erreur lors de la soumission du formulaire :', error);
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
  