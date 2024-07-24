<template>
	<div class="flex flex-col gap-2">
		<video class="bg-blue-100 rounded" ref="videoRef"></video>

		<Button v-if="manual && lastScannedData" theme="green" icon-right="check" @click="emits('qr-submit', lastScannedData)">
			Cliquer pour scanner ce code
		</Button>

		<slot />
		
		<i>debug:</i>
		<pre>{{ lastScannedData }}</pre>
	</div>
</template>

<script setup>
import { ref, onMounted, defineEmits } from "vue"
import QrScanner from "qr-scanner"
import { Button } from "frappe-ui";

const props = defineProps({
	manual: {
		type: Boolean,
		default: false,
	}
})

const emits = defineEmits(["qr-detected", "qr-scanned", "qr-submit"]);
const videoRef = ref()
const qrScanner = ref(null)

const lastScannedData = ref(null)

function onScan(data) {
	emits("qr-detected", data);

	if (lastScannedData.value !== data) {
		lastScannedData.value = data;
		emits("qr-scanned", data);
		if (!props.manual) {
			emits("qr-submit", data);
		}
	}
}

onMounted(() => {
	const videoElem = videoRef.value;
	if (videoElem) {
		qrScanner.value = new QrScanner(
			videoElem,
			({ data }) => {
				onScan(data);
			},
			{
				returnDetailedScanResult: true,
				highlightScanRegion: true,
				highlightCodeOutline: true,
			},
		);
		qrScanner.value.start()
	}
})
</script>