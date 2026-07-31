<script setup>
// The employee's skill map. Proficiency is a Frappe Rating, which persists a
// FRACTION of the scale (stars / options), not a star count — so the bar width is
// the raw value and the star figure is derived from it.
import { computed } from "vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import { formatDate } from "@/utils/format";

const props = defineProps({
	payload: { type: Object, default: () => ({}) },
});

const RATING_SCALE = 5;

const skills = computed(() =>
	(props.payload.skills || []).map((row) => ({
		...row,
		percent: Math.round(Number(row.proficiency || 0) * 100),
		stars: Math.round(Number(row.proficiency || 0) * RATING_SCALE),
	})),
);
const trainings = computed(() => props.payload.trainings || []);
</script>

<template>
	<div class="space-y-4">
		<section class="rounded-lg border border-gray-200 bg-white">
			<div class="border-b border-gray-100 px-4 py-3">
				<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Skills") }}
				</h3>
			</div>
			<AppEmptyState
				v-if="!skills.length"
				icon="lucide-award"
				:title="__('No skills recorded')"
				:description="__('This employee has no skill map yet.')"
			/>
			<ul v-else class="divide-y divide-gray-100">
				<li v-for="row in skills" :key="row.skill" class="px-4 py-3">
					<div class="flex items-baseline justify-between gap-3">
						<span class="truncate text-sm font-medium text-gray-900">{{
							row.skill
						}}</span>
						<span class="shrink-0 text-xs tabular-nums text-gray-500">
							{{ __("{0} / {1}", [row.stars, 5]) }}
						</span>
					</div>
					<!-- The numeric level above carries the meaning; the bar is redundant
					     reinforcement, so a viewer who cannot see it loses nothing. -->
					<div class="mt-1.5 h-1.5 w-full rounded-full bg-gray-100" aria-hidden="true">
						<div
							class="h-1.5 rounded-full bg-[var(--area-ink,theme(colors.blue.500))]"
							:style="{ width: `${row.percent}%` }"
						/>
					</div>
					<p v-if="row.evaluation_date" class="mt-1 text-xs text-gray-500">
						{{ __("Assessed {0}", [formatDate(row.evaluation_date)]) }}
					</p>
				</li>
			</ul>
		</section>

		<section v-if="trainings.length" class="rounded-lg border border-gray-200 bg-white">
			<div class="border-b border-gray-100 px-4 py-3">
				<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Trainings on the skill map") }}
				</h3>
			</div>
			<ul class="divide-y divide-gray-100">
				<li
					v-for="row in trainings"
					:key="`${row.training}-${row.training_date}`"
					class="flex items-center justify-between gap-3 px-4 py-2.5"
				>
					<span class="truncate text-sm text-gray-900">{{ row.training }}</span>
					<span class="shrink-0 text-xs text-gray-500">{{
						formatDate(row.training_date)
					}}</span>
				</li>
			</ul>
		</section>
	</div>
</template>
