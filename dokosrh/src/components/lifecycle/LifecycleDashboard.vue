<script setup>
import { computed, ref } from "vue";
import { createResource } from "frappe-ui";
import {
	Plus,
	UserPlus,
	CheckCircle,
	Clock,
	ListTodo,
} from "lucide-vue-next";

import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";

const props = defineProps({
	dashboard: {
		type: Object,
		required: true,
	},
});


const onboardingResource = createResource({
	url: props.dashboard.widgets?.find(
		(w) => w.type === "onboarding",
	)?.resource,
	auto: true,
});


const data = computed(() => onboardingResource.data || {});


const quickActions = computed(
	() => props.dashboard.quickActions || []
);



const showDialog = ref(false);
const editName = ref(null);
const editDoctype = ref(null);



function runAction(action) {
	if (action.action !== "create")
		return;

	editName.value = null;
	editDoctype.value = action.doctype;
	showDialog.value = true;
}



function onSubmitted() {

	onboardingResource.reload();

}

</script>



<template>

	<div class="space-y-6">


		<div class="flex items-center justify-between">

			<div>

				<h2 class="text-xl font-semibold text-ink-gray-9">
					{{ dashboard.title }}
				</h2>


				<p class="text-sm text-ink-gray-5">
					{{ __("Employee lifecycle overview") }}
				</p>

			</div>



			<div class="flex gap-2">

				<Button
					v-for="action in quickActions"
					:key="action.label"
					variant="solid"
					@click="runAction(action)"
				>

					<template #prefix>
						<Plus class="h-4 w-4" />
					</template>


					{{ action.label }}

				</Button>


			</div>


		</div>




		<div class="grid grid-cols-2 gap-4 md:grid-cols-4">


			<div class="rounded-xl border bg-white p-5">

				<UserPlus class="mb-3 h-5 w-5" />

				<div class="text-sm text-ink-gray-5">
					{{ __("New joiners") }}
				</div>

				<div class="mt-2 text-3xl font-semibold">
					{{ data.new_joiners || 0 }}
				</div>

			</div>



			<div class="rounded-xl border bg-white p-5">

				<Clock class="mb-3 h-5 w-5" />

				<div class="text-sm text-ink-gray-5">
					{{ __("Pending onboarding") }}
				</div>


				<div class="mt-2 text-3xl font-semibold">
					{{ data.pending || 0 }}
				</div>

			</div>




			<div class="rounded-xl border bg-white p-5">

				<ListTodo class="mb-3 h-5 w-5" />

				<div class="text-sm text-ink-gray-5">
					{{ __("Tasks pending") }}
				</div>


				<div class="mt-2 text-3xl font-semibold">
					{{ data.tasks_pending || 0 }}
				</div>

			</div>




			<div class="rounded-xl border bg-white p-5">

				<CheckCircle class="mb-3 h-5 w-5" />

				<div class="text-sm text-ink-gray-5">
					{{ __("Completed") }}
				</div>


				<div class="mt-2 text-3xl font-semibold">
					{{ data.completed || 0 }}
				</div>

			</div>


		</div>





		<div class="rounded-xl border bg-white p-5">

			<h3 class="mb-4 text-sm font-semibold uppercase text-ink-gray-6">
				{{ __("Onboarding pipeline") }}
			</h3>



			<div
				v-if="data.pipeline?.length"
				class="grid gap-4 md:grid-cols-5"
			>


				<div
					v-for="stage in data.pipeline"
					:key="stage.status"
					class="rounded-lg bg-surface-gray-2 p-4"
				>


					<div class="text-xs text-ink-gray-5">
						{{ stage.status }}
					</div>


					<div class="mt-2 text-2xl font-semibold">
						{{ stage.count }}
					</div>


				</div>


			</div>


			<div
				v-else
				class="text-sm text-ink-gray-5"
			>
				{{ __("No onboarding data yet") }}
			</div>


		</div>



		<ResourceFormDialog
			v-if="showDialog"
			v-model="showDialog"
			:doctype="editDoctype"
			:name="editName"
			@submitted="onSubmitted"
		/>


	</div>

</template>