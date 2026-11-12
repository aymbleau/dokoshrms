<script setup>
import { ref, watch } from "vue";
import { Button, Dialog, FormControl, toast } from "frappe-ui";
import dayjs from "@/utils/dayjs";
import { checkin, checkinStatus } from "@/data/attendance";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	logType: { type: String, required: true },
});
const emit = defineEmits(["submitted"]);

const time = ref("");

watch(open, (isOpen) => {
	if (isOpen) time.value = dayjs().format("YYYY-MM-DDTHH:mm");
});

async function submit() {
	if (!time.value || checkin.loading) return;
	try {
		await checkin.submit({
			log_type: props.logType,
			time: `${time.value.replace("T", " ")}:00`,
		});
		toast.success(props.logType === "IN" ? __("Checked in") : __("Checked out"));
		open.value = false;
		checkinStatus.reload();
		emit("submitted");
	} catch {
		toast.error(checkin.error?.messages?.[0] || __("Check-in failed"));
	}
}
</script>

<template>
	<Dialog
		v-model="open"
		:title="props.logType === 'IN' ? __('Check in') : __('Check out')"
	>
		<template #default>
			<FormControl
				v-model="time"
				type="datetime-local"
				:label="__('Date and time')"
				required
			/>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :disabled="checkin.loading" @click="open = false">
					{{ __("Cancel") }}
				</Button>
				<Button
					variant="solid"
					:loading="checkin.loading"
					:disabled="!time"
					@click="submit"
				>
					{{ props.logType === "IN" ? __("Check in") : __("Check out") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
