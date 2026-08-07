<script setup>
import { Mail, Briefcase, MapPin, CalendarDays } from "lucide-vue-next";

const props = defineProps({
	applicant: {
		type: Object,
		required: true,
	},
	status: {
		type: String,
		required: true,
	},
});

function initials(name) {
	return (
		name
			?.split(" ")
			.map((n) => n[0])
			.join("")
			.substring(0, 2)
			.toUpperCase() || "?"
	);
}

function formatDate(date) {
	if (!date) return "";

	return new Date(date).toLocaleDateString("fr-FR", {
		day: "numeric",
		month: "short",
	});
}
</script>

<template>
	<div
		class="cursor-grab rounded-xl border border-outline-gray-2 bg-white p-4 transition-all hover:shadow-md active:cursor-grabbing"
	>
		<!-- Identity -->
		<div class="flex items-start gap-3">
			<div
				class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-sm font-semibold text-ink-gray-7"
			>
				{{ initials(applicant.applicant_name) }}
			</div>

			<div class="min-w-0">
				<p class="truncate text-sm font-semibold text-ink-gray-9">
					{{ applicant.applicant_name }}
				</p>

				<p class="truncate text-xs text-ink-gray-5">
					{{ applicant.email_id }}
				</p>
			</div>
		</div>


		<!-- Position -->
		<div class="mt-4 space-y-1">
			<div class="flex items-center gap-2 text-sm text-ink-gray-8">
				<Briefcase class="h-4 w-4" />

				<span class="truncate">
					{{ applicant.job_opening?.designation || applicant.job_title }}
				</span>
			</div>

			<p class="text-xs text-ink-gray-5">
				{{ applicant.job_opening?.job_title }}
			</p>
		</div>


		<!-- Extra information -->
		<div class="mt-3 space-y-1 text-xs text-ink-gray-5">

			<div v-if="applicant.job_opening?.department">
				{{ applicant.job_opening.department }}
			</div>

			<div v-if="applicant.offer" class="text-amber-600">
				💼 {{ applicant.offer.status }}
			</div>

		</div>


		<!-- Footer -->
		<div class="mt-4 flex items-center justify-between">
			<span class="rounded-full bg-surface-gray-2 px-2 py-1 text-xs">
				{{ status }}
			</span>

			<span class="text-xs text-ink-gray-5">
				{{ formatDate(applicant.creation) }}
			</span>
		</div>
	</div>
</template>