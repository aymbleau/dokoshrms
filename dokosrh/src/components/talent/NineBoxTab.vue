<script setup>
// The nine-box grid: performance across, potential up. Each cell lists the people
// sitting in it, so a talent review meeting can work straight off this screen.
//
// The grid always renders all nine cells, empty ones included — an empty quadrant
// (nobody with high potential, say) is itself the finding.
import { computed, ref, watch } from "vue";
import { createResource } from "frappe-ui";
import { useRouter } from "vue-router";
import AppEmptyState from "@/components/AppEmptyState.vue";

const router = useRouter();
const reviewCycle = ref(null);

const nineBox = createResource({
	url: "hrms.api.dokosrh.get_nine_box",
	makeParams: () => ({ review_cycle: reviewCycle.value }),
	auto: true,
});

watch(reviewCycle, () => nineBox.reload());

// Rendered top-left to bottom-right: potential descends down the rows, performance
// ascends across the columns, which is how a nine-box is conventionally read.
const POTENTIAL_ROWS = ["High", "Medium", "Low"];
const PERFORMANCE_COLUMNS = ["Low", "Medium", "High"];

const cellsByPosition = computed(() => {
	const map = {};
	for (const cell of nineBox.data?.cells || []) {
		map[`${cell.potential}|${cell.performance}`] = cell;
	}
	return map;
});

function cellAt(potential, performance) {
	return cellsByPosition.value[`${potential}|${performance}`] || { employees: [], count: 0 };
}

// Top-right of the grid is where the talent is; bottom-left is where action is due.
// Tint follows that diagonal so the grid reads at a glance, but every cell also
// shows its name and count, so meaning is never carried by colour alone.
function cellTint(potential, performance) {
	const score = { Low: 0, Medium: 1, High: 2 };
	const total = score[potential] + score[performance];
	if (total >= 3) return "bg-surface-green-1 border-outline-green-2";
	if (total <= 1) return "bg-surface-red-1 border-outline-red-2";
	return "bg-surface-gray-2 border-outline-gray-2";
}

// The reviews tab opens records in a dialog rather than by URL, so this hands off
// to that list rather than deep-linking to a single review.
function openReviews() {
	router.push({ name: "Talent", params: { tab: "reviews" } });
}

const total = computed(() => nineBox.data?.total || 0);
const cycles = computed(() => nineBox.data?.cycles || []);
</script>

<template>
	<div class="space-y-4">
		<div class="flex flex-wrap items-center gap-2">
			<BFrappeLink
				v-model="reviewCycle"
				doctype="Appraisal Cycle"
				:placeholder="__('All cycles')"
				class="w-64"
			/>
			<span v-if="total" class="ml-auto text-sm text-ink-gray-5">
				{{ __("{0} employees positioned").replace("{0}", total) }}
			</span>
		</div>

		<AppEmptyState
			v-if="!nineBox.loading && !total"
			icon="lucide-grid"
			:title="__('No talent reviews yet')"
			:description="
				__('Position employees on the grid from the Talent Reviews tab to populate it.')
			"
		/>

		<div v-else class="flex gap-2">
			<!-- Y axis label -->
			<div class="flex items-center">
				<span
					class="whitespace-nowrap text-xs font-medium uppercase tracking-wide text-ink-gray-5"
					style="writing-mode: vertical-rl; transform: rotate(180deg)"
				>
					{{ __("Potential") }}
				</span>
			</div>

			<div class="min-w-0 flex-1 space-y-2">
				<div class="overflow-x-auto">
					<div class="grid min-w-[640px] grid-cols-3 gap-2">
						<template v-for="potential in POTENTIAL_ROWS" :key="potential">
							<div
								v-for="performance in PERFORMANCE_COLUMNS"
								:key="`${potential}-${performance}`"
								class="flex min-h-[7rem] flex-col gap-1 rounded-lg border p-2"
								:class="cellTint(potential, performance)"
							>
								<div class="flex items-baseline justify-between gap-2">
									<span class="text-xs font-semibold text-ink-gray-7">
										{{ cellAt(potential, performance).label }}
									</span>
									<span class="text-xs tabular-nums text-ink-gray-5">
										{{ cellAt(potential, performance).count }}
									</span>
								</div>
								<ul class="space-y-0.5">
									<li
										v-for="review in cellAt(potential, performance).employees"
										:key="review.name"
									>
										<button
											type="button"
											class="w-full truncate rounded px-1 text-left text-xs text-ink-gray-8 hover:bg-[var(--surface-white)] focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
											:aria-label="`${__('Open talent review for')} ${
												review.employee_name
											}`"
											@click="openReviews"
										>
											{{ review.employee_name }}
										</button>
									</li>
								</ul>
							</div>
						</template>
					</div>
				</div>

				<!-- X axis labels, aligned with the columns above -->
				<div class="overflow-x-auto">
					<div class="grid min-w-[640px] grid-cols-3 gap-2">
						<span
							v-for="performance in PERFORMANCE_COLUMNS"
							:key="performance"
							class="text-center text-xs text-ink-gray-5"
						>
							{{ performance }}
						</span>
					</div>
				</div>
				<p class="text-center text-xs font-medium uppercase tracking-wide text-ink-gray-5">
					{{ __("Performance") }}
				</p>
			</div>
		</div>
	</div>
</template>
