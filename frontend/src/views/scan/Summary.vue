<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">Scanner un QR code</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
				<qrScannerItem @qr-submit="handleQrScanned" />
			</div>
		</div>
		<div v-for="item in getListOfTimers()"
		class="flex flex-col gap-4 mt-2">
			<ItemTimerList :item="item" />
		</div>
	</div>
</template>

<script setup>
import qrScannerItem from "../../components/qrScannerItem.vue";
import ItemTimerList from '../../components/TimerListItem.vue';
import { upsertTimeLog, makeNewTimer, getListOfTimers } from './timerStore';
import { toast } from "frappe-ui";


function handleQrScanned(result) {
	console.log("SC	AN", result)
	const parsedResult = JSON.parse(result);

	const timeLog = makeNewTimer(parsedResult)
	console.log(timeLog)
	upsertTimeLog(timeLog)
	toast({
		title: "Success",
		text: 'Timer Started!',
		icon: "check-circle",
		position: "bottom-center",
		iconClasses: "text-green-500",
	})
}
</script>
