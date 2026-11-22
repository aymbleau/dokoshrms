<script setup>
// The onboarding "wow" signature element: an animated progress ring showing how
// much of the boarding checklist is done. Reused nowhere else on purpose — this
// is the one moment this screen is meant to be remembered by, per the area's
// existing "one hue per area" restraint (data-area tint), not a decoration
// pattern to scatter across other record pages.
import { computed } from "vue";

const props = defineProps({
	completed: { type: Number, required: true },
	total: { type: Number, required: true },
	size: { type: Number, default: 96 },
});

const percent = computed(() =>
	props.total > 0 ? Math.round((props.completed / props.total) * 100) : 0,
);
const isDone = computed(() => props.total > 0 && props.completed === props.total);

const radius = computed(() => props.size / 2 - 8);
const circumference = computed(() => 2 * Math.PI * radius.value);
const dashOffset = computed(
	() => circumference.value * (1 - percent.value / 100),
);
</script>

<template>
	<div
		class="relative inline-flex items-center justify-center"
		:style="{ width: `${size}px`, height: `${size}px` }"
		role="img"
		:aria-label="__('{0}% of onboarding tasks complete', [percent])"
	>
		<svg :width="size" :height="size" class="-rotate-90">
			<circle
				:cx="size / 2"
				:cy="size / 2"
				:r="radius"
				fill="none"
				stroke-width="6"
				class="text-surface-gray-2"
				stroke="currentColor"
			/>
			<circle
				:cx="size / 2"
				:cy="size / 2"
				:r="radius"
				fill="none"
				stroke-width="6"
				stroke-linecap="round"
				:stroke="isDone ? 'currentColor' : 'var(--area-ink, theme(colors.ink.gray.9))'"
				:class="isDone ? 'text-ink-green-7' : ''"
				:stroke-dasharray="circumference"
				:stroke-dashoffset="dashOffset"
				class="transition-[stroke-dashoffset] duration-700 ease-out motion-reduce:transition-none"
			/>
		</svg>

		<div class="absolute inset-0 flex flex-col items-center justify-center">
			<span
				class="text-lg font-semibold tabular-nums transition-transform duration-300 motion-reduce:transition-none"
				:class="isDone ? 'scale-110 text-ink-green-7' : 'text-ink-gray-9'"
			>
				{{ percent }}%
			</span>
			<span v-if="isDone" class="text-[10px] font-medium uppercase tracking-wide text-ink-green-7">
				{{ __("Ready") }}
			</span>
		</div>
	</div>
</template>