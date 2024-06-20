<template>
	<div>
		<ul>
			<template v-for="row in expense.expense_details">
				{{ amount }}
				<li :class="getRowColor(row)">
					{{ row.expense_type }} - {{ row.amount }} €
					<Button icon="edit" variant="solid" @click="setData(row)" />
				</li>
			</template>
		</ul>

		<form @submit.prevent="() => {}">
			<FormField v-model="data.expense_type" label="Expense Type" fieldtype="Link" options="Expense Claim Type" reqd />
			<FormField v-model="data.amount" label="Amount" fieldtype="Currency" reqd />
			<Button type="submit" @click="save" :icon="isNewRow ? 'plus' : 'save'" variant="solid" />

			{{ data }}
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
}
const data = reactive({ ...DEFAULTS })

// const expenseTypeOptions = [
//   { label: "Calls", value: "Calls" },
//   { label: "Medical", value: "Medical" },
//   { label: "Travel", value: "Travel" },
//   { label: "Food", value: "Food" },
//   { label: "Other", value: "Other"},
// ]

const setData = (resetData = {}) => {
	Object.assign(data, DEFAULTS, resetData)
}

const save = () => {
	const row = { ...data }
	emits("upsertExpenseDetail", row)

	setData()
}

const isNewRow = computed(() => {
	return !data.name
})

function getRowColor(row) {
	if (row.name === data.name) {
		return 'bg-yellow-300';
	} else {
		return '';
	}
}
</script>
