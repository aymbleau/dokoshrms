<template>
	<video class="bg-blue-100" ref="videoRef"></video>
	<div v-if="qrScanner">
		<button @click="qrScanner.start()">start</button>
		<button @click="qrScanner.stop()">stop</button>
	</div>
</template>

<script setup>
import { computed, ref } from "vue"
import QrScanner from 'qr-scanner'


const videoRef = ref()
const qrScanner = computed(() => {
	debugger
	const videoElem = videoRef.value;
	if (!videoElem) {
		return;
	}

	console.log(videoElem)

	return new QrScanner(
		videoElem,
		result => console.log('decoded qr code:', result),
		{
			returnDetailedScanResult: true,
			highlightScanRegion: true,
			highlightCodeOutline: true,
		},
	);
})
</script>