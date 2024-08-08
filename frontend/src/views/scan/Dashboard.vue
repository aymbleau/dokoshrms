<template>
    <BaseLayout :pageTitle="__('Scan a QR code')">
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
							{{ __("Manual entry") }}
						</Button>
					</router-link>
				</div>

                <div class="flex flex-col gap-4">
                    <div class="flex justify-between items-center text-lg text-gray-800 font-bold">{{ __("Timesheets list") }} 
                        <TimeSheetSubmitionDialog />
                    </div>
                    
                    <div class="flex flex-col bg-white rounded mt-5 overflow-auto">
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
                        label="Voir plus" 
                        :loading="loading" /> -->
                    </div>
                  </div>
            </div>
        </template>
    </BaseLayout>
</template>

<script setup>
import BaseLayout from '@/components/BaseLayout.vue';
import Summary from './Summary.vue';
import TimeSheetItems from '@/components/TimeSheetItems.vue';
import { timeLogsListResource } from './timerStore';
import { inject } from 'vue';
import TimeSheetSubmitionDialog from '../../components/TimeSheetSubmitionDialog.vue';


const __ = inject("$translate");
</script>