<template>
	<video class="bg-blue-100" ref="videoRef"></video>
	<div>{{ qrResult }}</div>
</template>

<script setup>
import {  ref, onMounted } from "vue"
import QrScanner from 'qr-scanner'

const qrResult = ref('')
const videoRef = ref()
let qrScanner = ref(null)

onMounted(() => {
	const videoElem = videoRef.value;
	if (videoElem) {
		qrScanner.value = new QrScanner(
			videoElem,
			result => {
				console.log('decoded qr code:', result)
				qrResult.value = result.data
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