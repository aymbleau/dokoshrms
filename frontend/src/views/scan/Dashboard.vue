<template>
	<BaseLayout :pageTitle="__('Scan a QR code', null, 'HRMS Scan')">
		<template #body>
			<div class="flex flex-col p-4 gap-7">
				<Summary />

				<router-link :to="{ name: 'ScanFormView' }" v-slot="{ navigate }">
					<Button @click="navigate" variant="solid" class="w-full py-5" icon-right="plus">
						{{ __("Manual entry", null, "HRMS Scan") }}
					</Button>
				</router-link>

				<TimeSheetStackColumns />

				<div class="flex flex-col gap-4">
					<div class="flex justify-between items-center text-lg text-gray-800 font-bold">
						{{ __("Timesheets", null, "HRMS Scan") }}
					</div>

					<TimeSheetSubmitionDialog />

					<div class="flex flex-col bg-white rounded overflow-auto">
						<TimeSheetItems
							v-for="timesheet in timeLogsListResource.data"
							:key="timesheet.name"
							:doc="timesheet"
						/>
					</div>
					<div class="flex flex-col">
						<!-- <Button
							v-if="timeLogsListResource.hasNext"
							@click="timeLogsListResource.next()"
							icon-right="chevron-down"
							variant="subtle"
							size="lg"
							:label="__('Load more')"
							:loading="loading"
						/> -->
					</div>
				</div>
			</div>
		</template>
	</BaseLayout>
</template>

<script setup>
import BaseLayout from "@/components/BaseLayout.vue";
import Summary from "./Summary.vue";
import TimeSheetItems from "@/components/TimeSheetItems.vue";
import { timeLogsListResource } from "./timerStore";
import TimeSheetSubmitionDialog from "../../components/TimeSheetSubmitionDialog.vue";
import TimeSheetStackColumns from '../../components/TimeSheetStackColumns.vue';
import { onIonViewWillEnter } from "@ionic/vue";

onIonViewWillEnter(() => {
	timeLogsListResource.fetch();
});
</script>
