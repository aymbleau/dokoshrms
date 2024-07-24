<template>
	<div>
		<div class="text-lg text-gray-800 font-bold">Scanner un QR code</div>
		<div class="flex flex-col gap-4 bg-white py-3 px-3.5 rounded-lg border-none">
			<div class="flex flex-row justify-between">
                <qrScannerItem manual @qr-submit="handleQrScanned" />
			</div>
		</div>
	</div>
</template>

<script setup>
import qrScannerItem from "../../components/qrScannerItem.vue";
import { useRouter } from "vue-router";
import { toast } from "frappe-ui";

const router = useRouter();

function handleQrScanned(result) {
	console.log('Données QR scannées :', result);

	toast({
		title: "Success",
		text: 'Timer Started!',
		icon: "check-circle",
		position: "bottom-center",
		iconClasses: "text-green-500",
	})
	router.push({ name: 'ScanFormView', query: { qrResult: result } })
}
</script>
