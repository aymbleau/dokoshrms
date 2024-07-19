<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">Scanner un QR code</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
                <qrScannerItem @qr-scanned="handleQrScanned" />
			</div>
		</div>
	</div>
</template>

<script setup>
import qrScannerItem from "../../components/qrScannerItem.vue";
import { ref } from "vue";
import { useRouter } from "vue-router";

const qrResult = ref('')

const router = useRouter();

function handleQrScanned(result) {
	qrResult.value = result;
	console.log('Données QR scannées :', result);
	const encodedResult = encodeURIComponent(JSON.stringify(result))
	router.push({ name: 'ScanFormView', query: { qrResult: encodedResult } })
}
</script>
