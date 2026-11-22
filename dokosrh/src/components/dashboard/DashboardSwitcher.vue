<script setup>

import { Button } from "frappe-ui";


defineProps({

	dashboards: {
		type: Array,
		required: true,
	},

	activeDashboard: {
		type: String,
		required: true,
	},

});


const emit = defineEmits([
	"update:activeDashboard"
]);


function selectDashboard(key) {

	emit(
		"update:activeDashboard",
		key
	);

}

</script>


<template>

	<div
		class="
			flex
			gap-2
			overflow-x-auto
			py-2
		"
	>

		<Button

			v-for="dashboard in dashboards"

			:key="dashboard.key"

			:variant="
				activeDashboard === dashboard.key
				? 'solid'
				: 'subtle'
			"

			size="sm"

			class="whitespace-nowrap"

			@click="selectDashboard(dashboard.key)"

		>

			<span
				class="
					flex
					items-center
					gap-2
					whitespace-nowrap
				"
			>

				<component
					:is="dashboard.icon"
					class="h-4 w-4"
				/>

				{{ dashboard.label }}

			</span>

		</Button>


	</div>

</template>