<script setup>
// Interactive star rating input. Frappe's Rating fieldtype persists a fraction
// of `max` (e.g. 0.6 for 3/5), not a star count — mirrors the read-only stars in
// RecordFieldView.vue so a field looks the same before and after it becomes
// editable here.
import { computed, ref } from "vue";
import { Star } from "lucide-vue-next";

const props = defineProps({
	max: { type: Number, default: 5 },
	disabled: { type: Boolean, default: false },
});

const model = defineModel({ type: Number, default: 0 });

const hovered = ref(null);

const filledStars = computed(() => {
	if (hovered.value !== null) return hovered.value;
	return Math.round(Number(model.value || 0) * props.max);
});

function setStars(n) {
	if (props.disabled) return;
	model.value = n / props.max;
}
</script>

<template>
	<span
		class="inline-flex items-center gap-0.5"
		role="radiogroup"
		:aria-label="__('Rating')"
		@mouseleave="hovered = null"
	>
		<button
			v-for="n in max"
			:key="n"
			type="button"
			role="radio"
			:aria-checked="n <= filledStars"
			:aria-label="__('{0} out of {1}', [n, max])"
			:disabled="disabled"
			class="rounded p-0.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 disabled:cursor-not-allowed"
			@mouseenter="!disabled && (hovered = n)"
			@click="setStars(n)"
		>
			<Star
				class="h-4 w-4"
				:class="n <= filledStars ? 'fill-amber-400 text-amber-400' : 'text-ink-gray-3'"
				aria-hidden="true"
			/>
		</button>
	</span>
</template>
