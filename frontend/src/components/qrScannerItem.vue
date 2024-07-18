<template>
	<video class="bg-blue-100" ref="videoRef"></video>
	<div>{{ qrResult }}</div>
</template>

<script setup>
import {  ref, onMounted, defineEmits } from "vue"
import QrScanner from 'qr-scanner'

const emits = defineEmits(['qr-scanned']);
const videoRef = ref()
let qrScanner = ref(null)

onMounted(() => {
	const videoElem = videoRef.value;
	if (videoElem) {
		qrScanner.value = new QrScanner(
			videoElem,
			result => {
				console.log('decoded qr code:', result)
				emits('qr-scanned', result.data);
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