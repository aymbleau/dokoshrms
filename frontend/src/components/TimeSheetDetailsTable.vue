<template>
	<div>
		<table class="flex flex-col gap-1">
			<th class="p-1 rounded flex flex-nowrap  gap-2">
				<td>Activity</td>
				<td>from time</td>
                <td>to time</td>
				<td>hrs</td>
                <td>Project</td>
			</th>
			<template v-for="row in timesheet.time_logs">
				<tr class="p-1 rounded border bg-gray-50 flex items-center gap-2" :class="getRowColor(row)" @click="setData(row)">
					<td class="flex-1 text-lg">{{ row.activity_type }}</td>
					<td class="text-right flex-1 ">{{ row.from_time }}</td>
					<td class="text-right flex-1 ">{{ row.hrs }}</td>
					<td class="text-right flex-1 ">{{ row.project }}</td>
					<td class="text-right flex-1 ">{{ row.is_billable }}</td>
					<td>
						<Button icon="edit-2" variant="ghost" />
					</td>
				</tr>
			</template>
		</table>

		<form @submit.prevent="() => {}" class="mt-3 p-3 rounded border bg-gray-50">
			<FormField v-model="data.activity_type" label="Activity Type" fieldtype="Link" options="Activity Type" reqd />
			<FormField v-model="data.from_time" label="From Time" fieldtype="Datetime" reqd />
			<FormField v-model="data.hrs" label="Hours" fieldtype="Float" reqd />
			<FormField v-model="data.project" label="'Project'" fieldtype="Link" opions="Project" reqd />
			<FormField v-model="data.is_billable" label="'Is Billable'" fieldtype="check" reqd />
			<Button v-if="data.activity_type" class="scale-120" type="submit" @click="save" :icon="isNewRow ? 'plus-circle' : 'save'" variant="ghost" />
		</form>
	</div>
</template>

<script setup>
import { reactive, computed, defineEmits } from "vue"
import FormField from "@/components/FormField.vue"

const props = defineProps({
	timesheet: {
		type: Object,
		required: true,
	},
})
const emits = defineEmits(["upsertTimesheetDetail", "deleteTimesheetDetail"])

const DEFAULTS = {
	name: null,
	activity_type: "",
    from_time: "",
    hrs: "",
    project: "",
	is_billable: "",
}
const data = reactive({ ...DEFAULTS })

const setData = (resetData = {}) => {
	Object.assign(data, DEFAULTS, resetData)
}

const save = () => {
	const row = { ...data }
	emits("upsertTimesheetDetail", row);
	setData()
}

const isNewRow = computed(() => {
	return !data.name
})

function getRowColor(row) {
	if (row.name === data.name) {
		return 'shadow-lg';
	}
}
</script>
