<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Dialog } from "frappe-ui";

type EmployeeOption = { name: string; employee_name: string };
type DayOption = { date: string; dayName: string };
type ShiftOption = { name: string; shift_type: string; start_time: string; end_time: string };

const props = defineProps<{
	modelValue: boolean;
	sourceEmployee: string;
	sourceDate: string;
	employees: EmployeeOption[];
	days: DayOption[];
	events: Record<string, Record<string, { shift?: ShiftOption[] }>>;
	loading?: boolean;
}>();
const emit = defineEmits<{
	"update:modelValue": [value: boolean];
	move: [target: { employee: string; date: string; shift: string }];
}>();
const __ = window.__;

const targetEmployee = ref("");
const targetDate = ref("");
const targetShift = ref("");
const targetShifts = computed(
	() => props.events?.[targetEmployee.value]?.[targetDate.value]?.shift || [],
);
const isSameCell = computed(
	() => targetEmployee.value === props.sourceEmployee && targetDate.value === props.sourceDate,
);

watch(
	() => props.modelValue,
	(open) => {
		if (open) {
			targetEmployee.value = props.sourceEmployee;
			targetDate.value = props.sourceDate;
			targetShift.value = "";
		}
	},
);

watch([targetEmployee, targetDate], () => {
	targetShift.value = "";
});

function submitMove() {
	if (!targetEmployee.value || !targetDate.value || isSameCell.value) return;
	emit("move", {
		employee: targetEmployee.value,
		date: targetDate.value,
		shift: targetShift.value,
	});
	emit("update:modelValue", false);
}
</script>

<template>
	<Dialog :model-value="modelValue" :title="__('Move shift')" size="md" @update:model-value="emit('update:modelValue', $event)">
		<template #default>
			<div class="space-y-4">
				<p class="text-sm text-ink-gray-6">{{ __("Choose an employee and date. Select an existing shift to swap assignments.") }}</p>
				<div>
					<label for="move-shift-employee" class="mb-1 block text-sm font-medium">{{ __("Employee") }}</label>
					<select id="move-shift-employee" v-model="targetEmployee" class="form-control w-full">
						<option v-for="employee in employees" :key="employee.name" :value="employee.name">{{ employee.employee_name }}</option>
					</select>
				</div>
				<div>
					<label for="move-shift-date" class="mb-1 block text-sm font-medium">{{ __("Date") }}</label>
					<select id="move-shift-date" v-model="targetDate" class="form-control w-full">
						<option v-for="day in days" :key="day.date" :value="day.date">{{ __(day.dayName) }} {{ day.date }}</option>
					</select>
				</div>
				<div v-if="targetShifts.length">
					<label for="move-shift-target" class="mb-1 block text-sm font-medium">{{ __("Swap with shift (optional)") }}</label>
					<select id="move-shift-target" v-model="targetShift" class="form-control w-full">
						<option value="">{{ __("Move to this date") }}</option>
						<option v-for="shift in targetShifts" :key="shift.name" :value="shift.name">{{ shift.shift_type }} · {{ shift.start_time }}–{{ shift.end_time }}</option>
					</select>
				</div>
				<p v-if="isSameCell" class="text-sm text-ink-amber-7" role="status">{{ __("Choose a different employee or date.") }}</p>
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="subtle" @click="emit('update:modelValue', false)">{{ __("Cancel") }}</Button>
				<Button variant="solid" :loading="loading" :disabled="!targetEmployee || !targetDate || isSameCell" @click="submitMove">{{ __("Move shift") }}</Button>
			</div>
		</template>
	</Dialog>
</template>
