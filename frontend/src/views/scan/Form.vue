<template>
	<ion-page>
		<ion-content :fullscreen="true">
			<div class="header-container bg-white shadow-sm py-4 px-3 sticky top-0 z-[1000]">
				<Button variant="ghost" class="!pl-0 hover:bg-white" @click="router.back()">
					<FeatherIcon name="chevron-left" class="h-5 w-5" />
				</Button>
				<h2 class="text-xl font-semibold text-gray-900 ml-4"></h2>
			</div>

			<form @submit.prevent="() => {}" class="p-4 flex flex-col min-h-screen bg-white gap-4">
				<template v-for="df in formFields" :key="df.fieldname">
					<FormField
						:fieldname="df.fieldname"
						:fieldtype="df.fieldtype"
						v-bind="df"
						v-model="timeLogData[df.fieldname]"
						:label="__(df.label, null, 'Timesheet Detail')"
						:description="__(df.description, null, 'Timesheet Detail')"
						:read-only="isDocReadOnly"
						v-if="df.fieldtype == 'Datetime' ? !!timeLogData[df.fieldname] : true"
					/>
				</template>
				</div>

				<div class="border bg-red-50 border-red-700 text-red-700 text-sm rounded p-4" v-if="submitError">
					{{ submitError }}
				</div>

				<div class="flex flex-col-reverse gap-3 sticky mt-auto bottom-4">
					<Button
						v-if="!isDocReadOnly"
						class="w-full rounded py-5"
						@click="submitForm(timeLogData)"
						variant="solid"
						:loading="loading"
						type="submit"
						icon-right="check"
					>
						{{ isAPendingTimer ? __("OK") : __("Save") }}
					</Button>
					<Button
						v-if="isAPendingTimer && !isDocReadOnly"
						class="w-full rounded py-5"
						@click="closeTimer()"
						variant="solid"
						:loading="loading"
						icon-right="check-circle"
					>
						{{ __("Stop timer", null, "HRMS Scan") }}
					</Button>
					<Button
						v-if="!isAPendingTimer && !isDocReadOnly"
						class="w-full rounded py-5"
						@click="startAsTimer()"
						variant="solid"
						:loading="loading"
						icon-right="clock"
					>
						{{ __("Start a timer", null, "HRMS Scan") }}
					</Button>
				</div>
			</form>
		</ion-content>
	</ion-page>
</template>

<script setup>
import { ref, watch, onMounted, computed } from "vue"
import { IonPage, IonContent } from "@ionic/vue"
import { frappeRequest, FeatherIcon, Button } from "frappe-ui"
import FormField from "../../components/FormField.vue"
import { useRouter } from "vue-router"
import { ISOLocaleString, upsertTimeLog, getTimeLog, isTimer, isReadOnly } from "./timerStore"
import { employeeResource } from "../../data/employee"
const router = useRouter()

const formFields = ref([])

const props = defineProps({
	id: {
		type: String,
		default: "",
	},
})

const timeLogData = ref({
	activity_type: "",
	from_time: ISOLocaleString(new Date()),
	to_time: ISOLocaleString(new Date()),
	project: "",
})

onMounted(async () => {
	try {
		const [tsFields, timeLogFields, ] = await Promise.all([
			frappeRequest({
				method: "GET",
				url: "hrms.api.get_doctype_fields",
				params: { doctype: "Timesheet" },
			}),
			frappeRequest({
				method: "GET",
				url: "hrms.api.get_doctype_fields",
				params: { doctype: "Timesheet Detail" },
			}),
			employeeResource.promise,
		])
		const employeeField = tsFields.find((df) => df.fieldname == "employee")
		const fields = [...timeLogFields, employeeField]

		formFields.value = getFilteredFields(fields)
	} catch (error) {
		console.error("Error:", error)
	}
})

watch(
	() => props.id,
	async (id) => {
		if (!id) {
			return populateFormWithQRData({})
		}
		try {
			var data = await getTimeLog(id)
		} catch (error) {
			console.warn(error)
			data = {}
		}
		populateFormWithQRData(data)
	},
	{ immediate: true }
)

function populateFormWithQRData(data) {
	timeLogData.value = {
		...data,
		employee: employeeResource?.data?.name,
		activity_type: data.activity_type || "",
		from_time: data.from_time ?? ISOLocaleString(new Date()),
		to_time: data.to_time ?? ISOLocaleString(new Date()),
		hours: data.hours || 0,
		project: data.project || "",
	}
}

const computeHours = () => {
	const fromDate = new Date(timeLogData.value.from_time)
	const toDate = new Date(timeLogData.value.to_time)

	if (isNaN(fromDate.getTime()) || isNaN(toDate.getTime())) {
		return 0
	}

	const diffInMilliseconds = toDate - fromDate
	return diffInMilliseconds / (1000 * 60 * 60)
}

watch(
	[() => timeLogData.value.from_time, () => timeLogData.value.to_time],
	() => {
		timeLogData.value.hours = computeHours()
	},
	{ immediate: true }
)

const loading = ref(false)
const submitError = ref("")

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
		"hours",
	]

	return fields
		.filter((field) => !excludeFields.includes(field.fieldname))
		.filter((field) => !field.fieldtype.match(/Break/));
}

async function submitForm(data) {
	try {
		submitError.value = ""
		loading.value = true
		await upsertTimeLog(data)
		router.back()
	} catch (error) {
		submitError.value = error.message || "An error occurred during form submission."
		console.error(error)
	} finally {
		loading.value = false
	}
}

const isAPendingTimer = computed(() => {
	return isTimer(timeLogData.value)
})

function startAsTimer() {
	submitForm({
		...timeLogData.value,
		to_time: "",
	})
}
function closeTimer() {
	submitForm({
		...timeLogData.value,
		to_time: ISOLocaleString(new Date()),
	})
}

const isDocReadOnly = computed(() => {
	return isReadOnly(timeLogData.value)
})
</script>
