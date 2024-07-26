<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">Scanner un QR code</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
				<qrScannerItem manual @qr-submit="handleQrScanned" />
			</div>
		</div>
		<div v-for="item in getListOfTimers()"
		class="flex flex-col gap-4 mt-2">
			<ItemTimerList :item="item" />
		</div>

		<hr>
		<pre>
			{{ timerStore }}
		</pre>
	</div>
</template>

<script setup>
import qrScannerItem from "../../components/qrScannerItem.vue";
import ItemTimerList from '../../components/TimerListItem.vue';
import { timerStore, upsertTimeLog, makeNewTimer, getListOfTimers } from './timerStore';


function handleQrScanned(result) {
	const parsedResult = JSON.parse(result);

	const timeLog = makeNewTimer(parsedResult)
	console.log(timeLog)
	upsertTimeLog(timeLog)
}
</script>
