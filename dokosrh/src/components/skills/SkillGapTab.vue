<script setup>
// Skill Gap tab of the Skills area: what each employee is missing against the job
// profile they are measured on. Rows come from hrms.api.dokosrh.get_skill_gap,
// which delegates to the Skill Gap Analysis report so the tab and the report can
// never disagree.
//
// Rows are read-only here; acting on a gap means raising a training need, which
// lands with the Training area.
import { computed, ref, watch } from "vue";
import { createResource, toast } from "frappe-ui";
import AppEmptyState from "@/components/AppEmptyState.vue";
import { errorMessage } from "@/utils/errors";

const filters = ref({
	department: null,
	designation: null,
	job_profile: null,
	essential_only: 0,
});

const gap = createResource({
	url: "hrms.api.dokosrh.get_skill_gap",
	makeParams: () => ({ ...filters.value }),
	auto: true,
});

// Refetch whenever a filter changes; the endpoint is cheap and the result set is capped.
watch(filters, () => gap.reload(), { deep: true });

const rows = computed(() => gap.data?.rows || []);
const total = computed(() => gap.data?.total || 0);
const truncated = computed(() => !!gap.data?.truncated);

function toggleEssentialOnly() {
	filters.value.essential_only = filters.value.essential_only ? 0 : 1;
}

// Turning a gap into a training need is the whole point of maintaining the skill
// referential: the row stops being a report line and becomes something somebody owns.
const raiseNeed = createResource({
	url: "hrms.hr.doctype.training_request.training_request.create_from_skill_gap",
});
const raisedFor = ref(new Set());
const raising = ref(null);

function rowKey(row) {
	return `${row.employee}|${row.skill}`;
}

async function raiseTrainingNeed(row) {
	raising.value = rowKey(row);
	try {
		await raiseNeed.submit({
			employee: row.employee,
			skill: row.skill,
			required_level: row.required_rating,
		});
		// The endpoint returns the existing request when one is already open, so this
		// reads as "covered" rather than promising a new record every time.
		raisedFor.value = new Set(raisedFor.value).add(rowKey(row));
		toast.success(__("Training need raised"));
	} catch (err) {
		toast.error(errorMessage(err) || __("Could not raise the training need"));
	} finally {
		raising.value = null;
	}
}
</script>

<template>
	<div class="space-y-3">
		<div class="flex flex-wrap items-center gap-2">
			<BFrappeLink
				v-model="filters.department"
				doctype="Department"
				:placeholder="__('All departments')"
				class="w-56"
			/>
			<BFrappeLink
				v-model="filters.job_profile"
				doctype="Job Profile"
				:placeholder="__('All job profiles')"
				class="w-56"
			/>
			<Button
				:variant="filters.essential_only ? 'solid' : 'subtle'"
				:aria-pressed="!!filters.essential_only"
				@click="toggleEssentialOnly"
			>
				{{ __("Essential skills only") }}
			</Button>
			<span v-if="total" class="ml-auto text-sm text-ink-gray-5">
				{{ __("{0} gaps").replace("{0}", total) }}
			</span>
		</div>

		<div v-if="gap.loading && !rows.length" class="py-8 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!rows.length"
			icon="lucide-target"
			:title="__('No skill gaps')"
			:description="
				__(
					'Everyone meets the level their job profile requires — or no job profile defines required skills yet.',
				)
			"
		/>

		<div v-else class="overflow-hidden rounded-lg border border-outline-gray-2 bg-[var(--surface-white)]">
			<div class="overflow-x-auto">
				<table class="w-full text-sm">
					<thead>
						<tr
							class="border-b border-outline-gray-2 bg-surface-gray-2 text-left text-xs uppercase tracking-wide text-ink-gray-5"
						>
							<th scope="col" class="px-3 py-2 font-medium">{{ __("Employee") }}</th>
							<th scope="col" class="px-3 py-2 font-medium">
								{{ __("Job Profile") }}
							</th>
							<th scope="col" class="px-3 py-2 font-medium">{{ __("Skill") }}</th>
							<th scope="col" class="px-3 py-2 font-medium">{{ __("Required") }}</th>
							<th scope="col" class="px-3 py-2 font-medium">{{ __("Current") }}</th>
							<th scope="col" class="px-3 py-2 text-right font-medium">
								{{ __("Gap") }}
							</th>
							<th scope="col" class="px-3 py-2 text-right font-medium">
								<span class="sr-only">{{ __("Actions") }}</span>
							</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="(row, index) in rows"
							:key="`${row.employee}-${row.skill}-${index}`"
							class="border-b border-outline-gray-1 last:border-0"
						>
							<td class="px-3 py-2 text-ink-gray-8">{{ row.employee_name }}</td>
							<td class="px-3 py-2 text-ink-gray-5">{{ row.job_profile }}</td>
							<td class="px-3 py-2 text-ink-gray-8">
								{{ row.skill }}
								<!-- Essential skills carry the badge, so severity is not colour-only. -->
								<BBadge v-if="row.is_essential" theme="orange" class="ml-1">
									{{ __("Essential") }}
								</BBadge>
							</td>
							<td class="px-3 py-2 text-ink-gray-5">
								{{ row.required_level_label }}
							</td>
							<td class="px-3 py-2 text-ink-gray-5">
								{{ row.current_level_label }}
							</td>
							<td
								class="px-3 py-2 text-right font-medium tabular-nums text-ink-gray-9"
							>
								{{ row.gap }}
							</td>
							<td class="px-3 py-2 text-right">
								<span
									v-if="raisedFor.has(rowKey(row))"
									class="text-xs text-ink-gray-5"
								>
									{{ __("Need raised") }}
								</span>
								<Button
									v-else
									variant="subtle"
									size="sm"
									:loading="raising === rowKey(row)"
									:aria-label="`${__('Raise a training need for')} ${
										row.employee_name
									} — ${row.skill}`"
									@click="raiseTrainingNeed(row)"
								>
									{{ __("Raise need") }}
								</Button>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</div>

		<p v-if="truncated" class="text-xs text-ink-gray-5">
			{{ __("Only the largest gaps are shown. Narrow the filters to see the rest.") }}
		</p>
	</div>
</template>
