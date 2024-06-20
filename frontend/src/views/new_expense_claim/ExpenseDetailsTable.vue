<template>
	<div>
		<table class="flex flex-col gap-1">
			<th class="p-1 rounded flex flex-nowrap  gap-2">
				<td class="text-left flex-1 font-bold">Expense Type</td>
				<td class="text-center flex-1 ">Amount</td>
				<td class="text-left flex-1 ">Tax Rate</td>
			</th>

			<template v-for="row in expense.expense_details">
				<tr class="p-1 rounded border bg-gray-50 flex items-center gap-2" :class="getRowColor(row)" @click="setData(row)">
					<td class="flex-1 font-bold">{{ row.expense_type }}</td>
					<td class="text-right flex-1 ">{{ row.amount }} €</td>
					<td class="text-right flex-1 ">{{ row.tax_rate }} %</td>
					<td>
						<Button icon="edit-2" variant="ghost" />
					</td>
				</tr>
			</template>
		</table>

		<form @submit.prevent="() => {}" class="m-2 p-2 bg-gray-50">
			<FormField v-model="data.expense_type" label="Expense Type" fieldtype="Link" options="Expense Claim Type" reqd />
			<FormField v-model="data.amount" label="Amount" fieldtype="Currency" reqd />
			<FormField v-model="data.tax_rate" label="Tax Rate" fieldtype="Percent" reqd />
			<Button class="scale-120" type="submit" @click="save" :icon="isNewRow ? 'plus-circle' : 'save'" variant="ghost" />
		</form>
	</div>
</template>

<script setup>
import { reactive, computed, defineEmits } from "vue"
import FormField from "@/components/FormField.vue"

// NOTE: cannot use 'submit' native event because Frappe UI forgets to add 'type' HTML attribute to buttons

const props = defineProps({
	expense: {
		type: Object,
		required: true,
	},
})
const emits = defineEmits(["upsertExpenseDetail", "deleteExpenseDetail"])

const DEFAULTS = {
	name: null,
	amount: "",
	expense_type: "",
	tax_rate: "",
	net_amount: "",
	tax_amount: "",
}
const data = reactive({ ...DEFAULTS })

const setData = (resetData = {}) => {
	Object.assign(data, DEFAULTS, resetData)
}

const save = () => {
	const row = { ...data }
	row.amount = +row.amount
	emits("upsertExpenseDetail", row)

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
