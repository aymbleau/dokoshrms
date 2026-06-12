<script setup lang="ts">
import { IonButton, IonIcon, IonModal } from "@ionic/vue"
import { camera, documentAttach } from "ionicons/icons"
import { computed, ref } from "vue"
import { Camera, CameraResultType } from "@capacitor/camera"
import { FileAttachment } from "@/composables"
import FilePreviewModal from "@/components/FilePreviewModal.vue"

const props = defineProps<{
	name: string
	modelValue: string
	disabled: boolean
}>()
const emits = defineEmits(["update:modelValue"])

const loading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const showPreviewModal = ref(false)

const isImageFile = computed(() =>
	/\.(gif|jpg|jpeg|tiff|png|svg)$/i.test(props.modelValue)
)
const fileName = computed(() => props.modelValue.split("/").pop() || "")

async function uploadReceipt(file: File) {
	try {
		loading.value = true
		const fileAttachment = new FileAttachment(file)
		const fileDoc = await fileAttachment.upload("Expense", props.name, "receipt")
		emits("update:modelValue", fileDoc.file_url)
	} catch (error) {
		console.error("Error uploading receipt:", error)
	} finally {
		loading.value = false
	}
}

async function takePicture() {
	try {
		const image = await Camera.getPhoto({
			quality: 90,
			allowEditing: true,
			resultType: CameraResultType.Uri,
		})

		const response = await fetch(image.webPath)
		const blob = await response.blob()
		const extension = blob.type.split("/")[1] || "png"
		const file = new File([blob], `photo.${extension}`, { type: blob.type })

		await uploadReceipt(file)
	} catch (error) {
		console.error("Error taking picture:", error)
	}
}

function openFilePicker() {
	fileInput.value?.click()
}

async function selectFile(event: Event) {
	const input = event.target as HTMLInputElement
	const file = input.files?.[0]
	if (file) await uploadReceipt(file)
	input.value = ""
}
</script>

<template>
	<div v-if="modelValue" class="relative">
		<img v-if="isImageFile" class="rounded" :src="modelValue" :alt="__('Receipt')" />
		<div
			v-else
			class="flex flex-row items-center rounded border bg-gray-100 p-3 text-sm text-gray-700"
		>
			<button type="button" class="grow truncate text-left" @click="showPreviewModal = true">
				{{ fileName }}
			</button>
		</div>
		<div v-if="!disabled" class="flex flex-row justify-end gap-1" :class="isImageFile && 'absolute bottom-0 right-0 p-1'">
			<ion-button class="m-0 shadow" size="small" color="light" :disabled="loading" @click="takePicture">
				{{ __("Replace") }}
				<ion-icon slot="end" :icon="camera" />
			</ion-button>
			<ion-button
				class="m-0 shadow"
				size="small"
				color="light"
				:disabled="loading"
				:aria-label="__('Replace with a file')"
				@click="openFilePicker"
			>
				<ion-icon slot="icon-only" :icon="documentAttach" />
			</ion-button>
		</div>
	</div>
	<div v-else-if="!disabled" class="flex flex-row flex-wrap items-center">
		<ion-button color="dark" :disabled="loading" @click="takePicture">
			{{ __("Receipt") }}
			<ion-icon slot="end" :icon="camera" />
		</ion-button>
		<ion-button color="dark" :disabled="loading" @click="openFilePicker">
			{{ __("Choose a file") }}
			<ion-icon slot="end" :icon="documentAttach" />
		</ion-button>
	</div>
	<input
		ref="fileInput"
		class="hidden"
		type="file"
		accept="image/*,application/pdf"
		@change="selectFile"
	/>
	<ion-modal :is-open="showPreviewModal" @didDismiss="showPreviewModal = false">
		<FilePreviewModal :file="{ file_url: modelValue, file_name: fileName }" />
	</ion-modal>
</template>

<style scoped>
ion-modal {
	--height: 100%;
}
</style>
