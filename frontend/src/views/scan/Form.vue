<template>
	<ion-page>
		<ion-content :fullscreen="true">
			<FormView
			v-if="timelogsFields.data"
			doctype="Timesheet"
			v-model="timelogsData"
			:isSubmittable="true"
			:fields="timelogsFields.data"
			showFormButton>

				<template #time_logs="{}">
					<TimeSheetDetailsTable
						:timesheet="timesheetData"
						@upsertTimesheetDetail="upsertTimesheetDetail"
                        @deleteTimesheetDetail="deleteTimesheetDetail"
					/>
				</template>
			</FormView>
		</ion-content>
	</ion-page>
</template>

<script setup>
import { ref, inject } from 'vue'
import { IonPage, IonContent } from "@ionic/vue"
import { createResource } from "frappe-ui"
import FormView from "@/components/FormView.vue"
import TimeSheetDetailsTable from '../../components/TimeSheetDetailsTable.vue'



const formFields = createResource({
	url: "hrms.api.get_doctype_fields",
	params: { doctype: "Timesheet" },
	transform(fields) {
		console.log("Fetched fields:", fields.map(f => f.fieldname));
		return applyFilters(getFilteredFields(fields))
	},
})
formFields.reload()

const timelogsFields = createResource({
	url: "hrms.api.get_doctype_fields",
	params: { doctype: "Timesheet Detail" },
	transform(fields) {
		console.log("Fetched fields:", fields.map(f => f.fieldname));
		return applyFilters(getFilteredFields(fields))
	},
})
timelogsFields.reload()

const props = defineProps({
    
        type: Object,
        required: false,
    
})

const employee = inject("$employee")

const timelogsData = ref({
})
const timesheetData = ref({
	employee: employee.data.name,
	company: employee.data.company,
})

// TODO: watch props?

function getFilteredFields(fields) {
	const excludeFields = ["naming_series"]
	const extraFields = [
        "exchange_rate",
        "status",
		"note",
		"parent_project",
		"currency",
		"customer",
		"expected_hours",
        "description",
		"task",
		"billing_hours",
		"costing_amount",
		"costing_rate",
		"billing_amount",
        "billing_rate",
		"base_costing_amount",
		"base_costing_rate",
		"base_billing_amount",
		"base_billing_rate",
		"billing_hours",
		"sales_invoice",
		"completed",
		"to_time",

	]

	if (!props.id) excludeFields.push(...extraFields)

	return fields
		.filter((field) => !excludeFields.includes(field.fieldname))
		.filter((field) => !field.fieldtype.match(/Break/))
}

function applyFilters(fields) {
	return fields.map((field) => {
		return field
	})
}
async function upsertTimesheetDetail(newData) {
	const table = timesheetData.value.time_logs

	for (const row of table) {
		if (row.name === newData.name) {
			Object.assign(row, newData)
			return
		}
		
	}
	newData.name = Math.random().toString().slice(2, 10)
	table.push(newData)
}

function deleteTimesheetDetail(row) {
	const table = timesheetData.value.time_logs
	console.log("deleteTimesheetDetail", row.name, table)
}

</script>
