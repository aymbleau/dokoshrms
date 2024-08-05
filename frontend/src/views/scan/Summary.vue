<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">{{ __("Scan a QR code") }}</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
				<CameraQR @qr-submit="handleQrScanned" />
			</div>
		</div>
		<div v-for="item in getListOfTimers()" class="flex flex-col gap-4 mt-2">
			<ItemTimerList :item="item" />
		</div>
	</div>
</template>

<script setup>
import CameraQR from "../../components/CameraQR.vue"
import ItemTimerList from "../../components/TimerItem.vue"
import { upsertTimeLog, makeNewTimer, getListOfTimers } from "./timerStore"
import { toast } from "frappe-ui"

function handleQrScanned(result) {
	try {
		var parsedResult = JSON.parse(result)
	} catch (error) {
		debugger
	}

	const timeLog = makeNewTimer(parsedResult)
	upsertTimeLog(timeLog)
	toast({
		title: "Success",
		text: __("Timer started"),
		icon: "check-circle",
		position: "bottom-center",
		iconClasses: "text-green-500",
	})
}
</script>
