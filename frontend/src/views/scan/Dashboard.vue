<template>
    <BaseLayout pageTitle="Scanner un QR code">
        <template #body>
            <div class="flex flex-col mt-7 mb-7 p-4 gap-7">
                <Summary />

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
                        :doc="timesheet" 
                        v-for="timesheet in listTimesheet.data" 
                        />
                    </div>
                    <div class="flex flex-col">
                        <Button @click="listTimesheet.next()" 
                        icon-right="chevron-down" 
                        variant="subtle" 
                        size="lg" 
                        label="Voir plus" />
                    </div>
                </div>
            </div>
        </template>
    </BaseLayout>
</template>

<script setup>
import { createListResource } from 'frappe-ui';
import BaseLayout from '@/components/BaseLayout.vue';
import Summary from './Summary.vue';
import RequestList from "@/components/RequestList.vue"
import TimeSheetItems from '@/components/TimeSheetItems.vue';

const listTimesheet = createListResource({
    auto: true,
    doctype: 'Timesheet',
    fields: ['*'],
    orderBy: 'creation desc',
    start: 0,
    pageLength: 5
});
</script>
