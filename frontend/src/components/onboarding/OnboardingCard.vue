<template>
	<div
		class="rounded-xl border p-4 bg-white"
	>
		<div class="flex justify-between">

			<div>

				<h2 class="font-semibold">
					{{ onboarding.employee_name }}
				</h2>

				<div class="text-sm text-gray-600">
					{{ onboarding.designation }}
				</div>

				<div class="text-sm text-gray-600">
					{{ onboarding.department }}
				</div>

			</div>


			<Badge>
				{{ onboarding.boarding_status }}
			</Badge>

		</div>


		<div class="mt-4">

			<div class="text-sm">
				{{ __("Joining date") }}
				:
				{{ onboarding.date_of_joining }}
			</div>

		</div>


		<div class="mt-4 flex justify-end">

			<Button
				variant="solid"
				@click="open"
			>
				{{ __("Open") }}
			</Button>

		</div>

	</div>
</template>


<script setup>
import { useRouter } from "vue-router"


const props = defineProps({
	onboarding: Object,
})


const router = useRouter()


function open() {
	router.push({
		name: "OnboardingDetails",
		params: {
			name: props.onboarding.name,
		},
	})

}

</script>