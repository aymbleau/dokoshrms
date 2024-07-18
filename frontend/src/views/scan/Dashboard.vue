<template>
    <BaseLayout pageTitle="Scanner un QR code">
        <template #body>
            <div class="flex flex-col mt-7 mb-7 p-4 gap-7">
                <Summary @qr-scanned="handleQrScanned"/>

                <div class="w-full">
					<router-link
						:to="{ name: 'ScanFormView' }"
						v-slot="{ navigate }"
					>
						<Button
							@click="navigate"
							variant="solid"
							class="w-full py-5 text-base"
						>
							{{ __("Entrée manuelle") }}
						</Button>
					</router-link>
				</div>

                <div class="flex flex-col gap-4">
                    <div class="text-lg text-gray-800 font-bold">Liste des QRCode</div>
                    <div class="flex flex-col bg-white rounded mt-5 overflow-auto">
                        <TimeSheetItems 
                        v-for="timesheet in timeLogs.data" 
                        :key="timesheet.name" 
                        :doc="timesheet" />
                    </div>
                    <div class="flex flex-col">
                        <Button 
                        @clic="timeLogs.next()"
                        icon-right="chevron-down" 
                        variant="subtle" 
                        size="lg" 
                        label="Voir plus" 
                        :loading="loading" />
                    </div>
                  </div>
            </div>
        </template>
    </BaseLayout>
</template>

<script setup>
import { createResource, } from 'frappe-ui';
import BaseLayout from '@/components/BaseLayout.vue';
import Summary from './Summary.vue';
import TimeSheetItems from '@/components/TimeSheetItems.vue';

const start = new Date();
start.setDate(1);
const end = new Date();


const timeLogs = createResource({
    auto: true,
    url: 'erpnext.projects.doctype.timesheet.timesheet.get_time_logs',
    method: 'GET',
    params: {
        start: start,
        end: end,
        filters: JSON.stringify([]),
    },
    transform(timeLogs) {
        console.log("Received data:", timeLogs);
        return timeLogs.data ;
    },
});

</script>
