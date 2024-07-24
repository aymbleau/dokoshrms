<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">Scanner un QR code</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
				<qrScannerItem manual @qr-submit="handleQrScanned" />
			</div>
		</div>
		<div v-for="item in timerStore"
		class="flex flex-col gap-4 mt-2">
			<ItemTimerList :item="item" />
		</div>
	</div>
</template>

<script setup>
import qrScannerItem from "../../components/qrScannerItem.vue";

import { toast } from "frappe-ui";
import { upsertTimerLog, ISOLocaleString } from "./timerStore";
import ItemTimerList from '../../components/TimerListItem.vue';
import { timerStore } from './timerStore';



function handleQrScanned(result) {
	const parsedResult = JSON.parse(result);

	toast({
		title: "Success",
		text: 'Timer Started!',
		icon: "check-circle",
		position: "bottom-center",
		iconClasses: "text-green-500",
	})

	const timeLog = {
		...parsedResult,
		from_time: ISOLocaleString(new Date()),
		to_time: null,
	}
	upsertTimerLog(timeLog)
}
</script>
