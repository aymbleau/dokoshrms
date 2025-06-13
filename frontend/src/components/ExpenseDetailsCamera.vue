<script setup lang="ts">
import { IonButton, IonIcon } from "@ionic/vue"
import { camera } from "ionicons/icons"
import { computed, ref } from "vue"
import { Camera, CameraResultType } from "@capacitor/camera"
import { FileAttachment } from "@/composables"

const props = defineProps<{
	name: string
	modelValue: string
	disabled: boolean
}>()
const emits = defineEmits(["update:modelValue"])

const loading = ref(false)

async function takePicture() {
	try {
		loading.value = true
		const image = await Camera.getPhoto({
			quality: 90,
			allowEditing: true,
			resultType: CameraResultType.Uri,
		})

		const response = await fetch(image.webPath)
		const blob = await response.blob()
		const file = new File([blob], "photo.png", { type: blob.type })

		const fileAttachment = new FileAttachment(file)

		const fileDoc = await fileAttachment.upload("Expense", props.name, "receipt")
		emits('update:modelValue', fileDoc.file_url)
	} catch (error) {
		console.error("Error taking picture:", error)
	} finally {
		loading.value = false
	}
}
</script>

<template>
	<div v-if="modelValue" class="relative">
		<img class="rounded" :src="modelValue" :alt="__('Receipt')" />
		<div class="absolute bottom-0 right-0 p-1">
			<ion-button v-if="!disabled" class="m-0 shadow" size="small" color="light" @click="takePicture">
				{{ __("Replace") }}
				<ion-icon slot="end" :icon="camera" />
			</ion-button>
		</div>
	</div>
	<ion-button v-else-if="!disabled" color="dark" @click="takePicture">
		{{ __("Receipt") }}
		<ion-icon slot="end" :icon="camera" />
	</ion-button>
	<!-- <FormField v-model="modelValue" label="" fieldtype="Attach" /> -->
</template>
