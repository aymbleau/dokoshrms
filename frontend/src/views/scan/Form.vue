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
				</template>
			</FormView>
		</ion-content>
	</ion-page>
</template>

  <script setup>
  import { ref, inject } from 'vue'
  import { IonPage, IonContent } from "@ionic/vue"
  import { createResource, frappeRequest } from "frappe-ui"
  import { add_time_log, update_time_log } from '../../data/timesheet'
  import FormView from "@/components/FormView.vue"
  
  const formFields = createResource({
	url: "hrms.api.get_doctype_fields",
	params: { doctype: "Timesheet Detail" },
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
  });
  
  const employee = inject("$employee");
  
  const timeLogData = ref({
	from_time: new Date().toISOString(),
	to_time: new Date().toISOString(),
	hours: 0,
	project: '',
	activity_type: ''
  });
  
  const loading = ref(false);
  const submitError = ref('');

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

  async function submitForm() {
  try {
    submitError.value = '';
    loading.value = true;

    if (!timeLogData.value.hours || !timeLogData.value.activity_type) {
      throw new Error("Hours and Activity Type are required.");
    }


    timeLogData.value.parenttype = "Timesheet";
    timeLogData.value.parent = props.id;
    timeLogData.value.parentfield = "time_logs";

    const method = props.id ? 'erpnext.projects.doctype.timesheet.timesheet.update_time_log' : 'erpnext.projects.doctype.timesheet.timesheet.add_time_log';

    console.log('Données à envoyer :', timeLogData.value);

    const result = await frappeRequest({
      method: 'POST',
      url: '/api/method/erpnext.projects.doctype.timesheet.timesheet.update_time_log',
      data: {
        values: timeLogData.value
      }
    });

    console.log('Réponse du serveur :', result);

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
	  to_time: new Date().toISOString(),
	  hours: 0,
	  project: '',
	  activity_type: ''
	};
  }
  </script>
  