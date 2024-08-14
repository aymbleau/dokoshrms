<template #body>
	<div class="flex flex-col">
		<div class="flex flex-row justify-between overflow-auto gap-1">
			<div v-for="[date, items] in groupedDetails" :key="date" class="flex flex-col shrink-0 w-[40vw]">
				<div class="font-bold">
					{{ formatDate(new Date(date)) }}
				</div>
				<div class="class flex flex-col grow bg-white rounded-sm">
					<template v-for="detail in items" :key="detail.name">
						<TimeSheetStackItem :detail="detail" />
					</template>

					<div v-if="totalHoursPerDay[date]" class="font-bold self-center rounded-full px-4 bg-gray-400 mt-3">
							{{ totalHoursPerDay[date] }}
					</div>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { ref, watch, computed } from 'vue';
import TimeSheetStackItem from './TimeSheetStackItem.vue';
import { createResource } from 'frappe-ui';
import { onBeforeRouteUpdate } from 'vue-router';
import { formatDuration } from '../composables/formatDuration';

const dateStart = ref(new Date("2024-08-12"))
const dateEnd = ref(new Date("2024-08-19"))

const timesheets_details = createResource({
	auto: false,
	method: 'GET',
	url: '/api/method/erpnext.projects.doctype.timesheet.timesheet.get_timesheet_details',
	transform(timesheets) {
		return timesheets.data;
	},
	makeParams() {
		return {
			dt_start: dateStart.value.toISOString().slice(0, 10),
			dt_end: dateEnd.value.toISOString().slice(0, 10),
		}
	},
});

onBeforeRouteUpdate(() => timesheets_details.fetch())

watch(() => ([dateStart.value, dateEnd.value]), () => timesheets_details.fetch(), { immediate: true })

const groupedDetails = computed(() => {
	if (timesheets_details.data) {
		/** @type {Array<[string, { employee: string, project: string, sum_hours: number }[]]>} */
		const data = Object.entries(timesheets_details.data)
		data.sort((a, b) => a[0].localeCompare(b[0]))
		return data
	}
});

function formatDate(/** @type {Date} */ date) {
	const format = {
		year: "numeric",
		month: "short",
		day: "numeric",
		weekday: "long",
	}

	const today = new Date()
	if (date.getFullYear() === today.getFullYear()) {
		delete format.year

		if (date.getMonth() == today.getMonth()) {
			delete format.month
		}
	}

	try {
		const formatter = new Intl.DateTimeFormat(frappe.boot.lang, format)
		return formatter.format(date)
	} catch (error) {
		console.error(error)
		return String(date)
	}
}
const totalHoursPerDay = computed(() => {
	if (groupedDetails.value){
		/** @type {Record<string, number>} */
		const result = {};

		groupedDetails.value.forEach(([date_start, rows]) => {
			if (!result[date_start]) {
				result[date_start] = 0;
			}
			const totalHours = rows.reduce((sum, it) => sum + it.sum_hours, 0);

			result[date_start] = formatDuration(3.6e6 * totalHours, "short");
		});

		return result;
	}
	return {};
});
</script>