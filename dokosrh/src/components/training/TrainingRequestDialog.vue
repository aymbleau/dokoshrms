<script setup>
import { computed, reactive, ref, watch } from "vue";
import { createResource, Dialog, ErrorMessage, FormControl, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";
import { formatDate } from "@/utils/format";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	program: { type: Object, default: null },
});
const emit = defineEmits(["submitted"]);

const request = createResource({ url: "hrms.api.dokosrh.request_training" });
const error = ref("");
const form = reactive({ training_event: "" });

const sessionOptions = computed(() =>
	(props.program?.upcoming_events || []).map((event) => ({
		label: `${formatDate(event.start_time)} · ${event.event_name}`,
		value: event.name,
	})),
);

const hasUpcomingSessions = computed(() => sessionOptions.value.length > 0);
const canSubmit = computed(() => !hasUpcomingSessions.value || !!form.training_event);

function reset() {
	form.training_event = "";
	error.value = "";
}

watch(open, (isOpen) => {
	if (isOpen) reset();
});

async function submit() {
	error.value = "";
	try {
		await request.submit({
			training_program: props.program?.name,
			training_event: form.training_event || null,
		});
		toast.success(
			hasUpcomingSessions.value
				? __("Participation request submitted")
				: __("You are now on the waiting list"),
		);
		open.value = false;
		emit("submitted");
	} catch {
		error.value = errorMessage(request.error) || __("Could not submit participation request");
	}
}
</script>

<template>
	<Dialog
		v-model="open"
		:options="{ title: __('Request to participate in {0}', [props.program?.training_program || '']) }"
	>
		<template #body-content>
			<div class="space-y-4">
				<FormControl
					v-if="hasUpcomingSessions"
					type="select"
					:label="__('Upcoming session')"
					:options="sessionOptions"
					v-model="form.training_event"
				/>
				<p v-else class="text-sm text-ink-gray-6">
					{{ __("No sessions are currently scheduled. You can join the waiting list and HR will contact you when a session is planned.") }}
				</p>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="request.loading"
					:disabled="!canSubmit"
					@click="submit"
				>
				{{ hasUpcomingSessions ? __("Request to participate") : __("Join waiting list") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
