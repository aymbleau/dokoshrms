<script setup>
import ApplicantCard from "@/components/recruitment/ApplicantCard.vue";

defineProps({
	column: { type: Object, required: true },
	stage: { type: Object, default: () => ({}) },
	countLabel: { type: [String, Number], required: true },
	totalApplicants: { type: Number, required: true },
	isFiltered: { type: Boolean, default: false },
	isDragOver: { type: Boolean, default: false },
	moveTargets: { type: Array, default: () => [] },
});

const emit = defineEmits([
	"drag-over",
	"drag-leave",
	"drop",
	"drag-start",
	"drag-end",
	"move-applicant",
]);

function forwardMove(...args) {
	emit("move-applicant", ...args);
}
</script>

<template>
	<section
		:aria-labelledby="`pipeline-column-${column.status}`"
		class="flex h-[calc(100vh-280px)] w-80 shrink-0 flex-col rounded-xl border p-3 transition-colors"
		:class="
			isDragOver
				? 'border-[color:var(--area-ink,#1f2937)] bg-surface-gray-2'
				: 'border-outline-gray-2 bg-surface-gray-1'
		"
		@dragover.prevent="$emit('drag-over', column.status)"
		@dragleave="$emit('drag-leave', column.status)"
		@drop.prevent="$emit('drop', column.status, stage.label || column.status)"
	>
		<div class="mb-3 shrink-0 border-b border-outline-gray-2 px-1 pb-3">
			<div class="flex items-center justify-between gap-2">
				<h3
					:id="`pipeline-column-${column.status}`"
					class="flex min-w-0 items-center gap-2 text-sm font-semibold text-ink-gray-8"
				>
					<component
						:is="stage.icon"
						v-if="stage.icon"
						class="h-4 w-4 shrink-0 text-ink-gray-6"
					/>
					<span class="truncate">{{ stage.label || column.status }}</span>
				</h3>

				<span
					class="shrink-0 rounded-full bg-surface-gray-3 px-2 py-0.5 text-xs font-semibold text-ink-gray-6"
				>
					{{ countLabel }}
				</span>
			</div>

			<p class="mt-1 text-xs text-ink-gray-5">
				{{
					totalApplicants === 1
						? __("1 candidate")
						: __("{0} candidates", [totalApplicants])
				}}
			</p>
		</div>

		<div class="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
			<ApplicantCard
				v-for="applicant in column.applicants"
				:key="applicant.name"
				:applicant="applicant"
				:status="column.status"
				:status-label="stage.label || column.status"
				:move-targets="moveTargets"
				draggable="true"
				@dragstart="$emit('drag-start', applicant, column.status)"
				@dragend="$emit('drag-end')"
				@move-applicant="forwardMove"
			/>

			<div
				v-if="!column.applicants.length"
				class="flex min-h-24 items-center justify-center rounded-lg border border-dashed border-outline-gray-2 px-3 py-6 text-center"
			>
				<p class="text-xs text-ink-gray-4">
					{{ isFiltered ? __("No matching candidates") : __("Drop candidates here") }}
				</p>
			</div>
		</div>
	</section>
</template>
