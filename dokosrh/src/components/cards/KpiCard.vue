<script setup>

import { Card } from "frappe-ui";

defineProps({

	label: {
		type: String,
		required: true,
	},

	value: {
		type: [String, Number],
		default: 0,
	},

	icon: {
		default: null,
	},

});

const emit = defineEmits(["click"]);

</script>


<template>

<Card
	class="
		cursor-pointer
		transition
		hover:shadow-lg
		hover:-translate-y-1
		duration-200
	"
    @click="$emit('click')"
>

	<div class="flex items-center justify-between p-5">


		<div>

			<p class="text-sm text-ink-gray-5">
				{{ label }}
			</p>


			<p class="mt-2 text-3xl font-semibold text-ink-gray-9">
				{{ value }}
			</p>


		</div>


		<div
			v-if="icon"
			class="
				flex
				items-center
				justify-center
				h-12
				w-12
				rounded-xl
				bg-surface-gray-2
			"
		>

			<component
				:is="icon"
				class="
					h-6
					w-6
					text-ink-gray-7
				"
			/>

		</div>


	</div>

</Card>

</template>