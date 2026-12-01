<script setup>
import { computed, ref, watch } from "vue";
import { Badge, Button, Dialog, LoadingIndicator } from "frappe-ui";
import { call, month_label } from "../utils.js";

// An action on one month, such as booking a month of payroll: pick the month in a year
// grid that shows what each month already has, then run it. A month already booked
// opens its run instead.

const props = defineProps({
	action: { type: Object, default: null },
	company: { type: String, required: true },
	provider: { type: String, required: true },
	run: { type: Function, required: true },
});
const open = defineModel("open", { type: Boolean, default: false });

const frappe = window.frappe;
const __ = window.__;
const moment = window.moment;

const RUN_DOCTYPE = "Payfit Accounting Run";
const RUN_TONES = { Draft: "orange", Submitted: "green", Cancelled: "red" };

const now = moment();
const current = { year: now.year(), month: now.month() + 1 };
const year = ref(current.year);
const selected = ref(null);
const runs = ref(null);
const running = ref(false);
const grid = ref(null);

function is_future(month) {
	return year.value > current.year || (year.value === current.year && month > current.month);
}

const months = computed(() =>
	Array.from({ length: 12 }, (_, index) => {
		const month = index + 1;
		const name = month_label(year.value, month, { month: "long" });
		return { month, name, run: runs.value?.[month] || null, future: is_future(month) };
	}),
);

async function load() {
	runs.value = null;
	const result = await call("run_action", {
		company: props.company,
		provider: props.provider,
		action: "month_runs",
		args: { year: year.value },
	});
	runs.value = result.data || {};
}

watch(open, (is_open) => {
	if (!is_open) return;
	const previous = moment().subtract(1, "month");
	year.value = previous.year();
	selected.value = { year: previous.year(), month: previous.month() + 1 };
	load();
});
watch(year, () => open.value && load());

function is_selected(month) {
	return selected.value?.year === year.value && selected.value?.month === month;
}

function select(month, focus = false) {
	if (month < 1 || month > 12 || is_future(month)) return;
	selected.value = { year: year.value, month };
	if (focus) grid.value?.querySelector(`[data-month="${month}"]`)?.focus();
}

// arrows move through the grid, three months a row
function on_keydown(event) {
	const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3 };
	if (!(event.key in moves)) return;
	event.preventDefault();
	const from = Number(event.target?.dataset?.month) || selected.value?.month || 1;
	select(from + moves[event.key], true);
}

const selected_run = computed(() =>
	selected.value?.year === year.value ? runs.value?.[selected.value.month] : null,
);
const booked = computed(() => selected_run.value && selected_run.value.status !== "Cancelled");
const label = computed(() =>
	selected.value ? month_label(selected.value.year, selected.value.month) : "",
);

const summary = computed(() => {
	if (!selected.value) return "";
	if (booked.value) {
		return __("The payroll of {0} is already booked in {1}.", [
			label.value,
			selected_run.value.journal_entry || selected_run.value.name,
		]);
	}
	if (selected_run.value) {
		return __("The entry of {0} was cancelled. A new one will be fetched from PayFit.", [
			label.value,
		]);
	}
	return __(
		"The payroll of {0} will be fetched from PayFit as a draft journal entry and a payroll summary.",
		[label.value],
	);
});

const confirm_label = computed(() => {
	if (booked.value) return __("Open");
	if (selected_run.value) return __("Regenerate");
	return __("Generate {0}", [label.value]);
});

// a tile stays reachable by keyboard when the selection is in another year
const focusable = computed(() => {
	if (selected.value?.year === year.value) return selected.value.month;
	return months.value.find((m) => !m.future)?.month;
});

async function confirm() {
	if (booked.value) {
		open.value = false;
		frappe.set_route("Form", RUN_DOCTYPE, selected_run.value.name);
		return;
	}
	running.value = true;
	try {
		const result = await props.run(props.action.id, { ...selected.value });
		open.value = false;
		if (result?.data) frappe.set_route("Form", RUN_DOCTYPE, result.data);
	} finally {
		running.value = false;
	}
}
</script>

<template>
	<Dialog v-model:open="open" size="lg" :title="action?.label" :message="company">
		<div class="flex flex-col gap-4">
			<div class="flex items-center justify-between">
				<Button
					icon="lucide-chevron-left"
					variant="ghost"
					:label="__('Previous year')"
					@click="year -= 1"
				/>
				<h3 class="text-lg font-semibold text-ink-gray-9" aria-live="polite">
					{{ year }}
				</h3>
				<Button
					icon="lucide-chevron-right"
					variant="ghost"
					:label="__('Next year')"
					:disabled="year >= current.year"
					@click="year += 1"
				/>
			</div>

			<div v-if="!runs" class="flex justify-center py-10">
				<LoadingIndicator class="size-6 text-ink-gray-5" />
			</div>
			<div
				v-else
				ref="grid"
				class="grid grid-cols-3 gap-2"
				role="group"
				:aria-label="__('Months of {0}', [year])"
				@keydown="on_keydown"
			>
				<button
					v-for="item in months"
					:key="item.month"
					type="button"
					:data-month="item.month"
					class="flex flex-col items-start gap-1 rounded-lg border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 disabled:cursor-default disabled:opacity-50"
					:class="
						is_selected(item.month)
							? 'border-outline-gray-5 bg-surface-gray-2'
							: 'border-outline-gray-2 hover:bg-surface-gray-1'
					"
					:disabled="item.future"
					:aria-pressed="is_selected(item.month)"
					:tabindex="item.month === focusable ? 0 : -1"
					@click="select(item.month)"
				>
					<span class="text-sm font-medium capitalize text-ink-gray-9">{{
						item.name
					}}</span>
					<Badge
						v-if="item.run"
						:label="__(item.run.status)"
						:theme="RUN_TONES[item.run.status] || 'gray'"
						size="sm"
					/>
					<span v-else class="text-xs text-ink-gray-5">{{ __("Not generated") }}</span>
				</button>
			</div>

			<p class="text-sm text-ink-gray-6" aria-live="polite">{{ summary }}</p>
		</div>

		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :label="__('Cancel')" @click="open = false" />
				<Button
					:label="confirm_label"
					variant="solid"
					:disabled="!selected || !runs"
					:loading="running"
					@click="confirm"
				/>
			</div>
		</template>
	</Dialog>
</template>
