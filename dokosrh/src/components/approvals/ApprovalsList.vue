<script setup>
// "Mes validations" list — one of the approvalsArea tabs (all / expenses /
// leaves). Renders the single server-scoped dataset of get_approvals_inbox
// (pending items + authorised history): the tab narrows it by doctype, the
// quick filters below narrow it further, and neither can widen it — access is
// restricted server-side (designated approver + Frappe permissions).
//
// Approve/Reject only ever appear on rows the SERVER flagged `pending`.
// Decided history is display-only: _decide_request refuses to change an
// already-submitted document, so a stale row fails server-side, never
// silently.
//
// Status conventions (kept distinct on purpose):
//   Leave Application → `status` IS the decision (Open = awaiting).
//   Expense Claim     → `approval_status` is the decision; `status` is the
//                       accounting cascade (Unpaid, Paid, …), shown as a
//                       muted line under the decision badge.
//
// Filtering and sorting are client-side on purpose: the dataset is already
// scoped server-side to the caller's own approver perimeter and bounded by it.
import { computed, ref } from "vue";
import { toast } from "frappe-ui";
import { BBadge } from "dokos-ui";
import { ArrowDown, ArrowUp, Check, ExternalLink, X } from "lucide-vue-next";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { approvalsInbox, approveRequest, rejectRequest } from "@/data/approvals";
import { session } from "@/data/session";
import { formatAmount, formatDate, formatDateRange, formatNumber } from "@/utils/format";

const props = defineProps({
    // The current view: pending decisions or read-only history.
    view: {
        type: String,
        default: "pending",
        validator: (value) => ["pending", "history"].includes(value),
    },
});


const search = ref("");

const typeFilter = ref("all");

const typeOptions = computed(() => [
    { label: __("All Approvals"), value: "all" },
    ...(session.isHR || session.roles.includes("Expense Approver") ||
        (approvalsInbox.data || []).some((row) => row.doctype === "Expense Claim")
        ? [{ label: __("Expense Claims"), value: "Expense Claim" }]
        : []),
    { label: __("Leave Applications"), value: "Leave Application" },
]);

// all | pending | Approved | Rejected | Cancelled — the validation DECISION.
const statusFilter = ref("all");
// null = the server order (pending first, then most recent); a header click overrides it.
const sort = ref(null); // { key: "date" | "employee" | "decision" | "days" | "amount", direction }

const busy = ref("");

const statusOptions = computed(() =>
    props.view === "pending"
        ? [
              { label: __("All Statuses"), value: "all" },
              { label: __("Pending"), value: "pending" },
          ]
        : [
              { label: __("All Statuses"), value: "all" },
              { label: __("Approved"), value: "Approved" },
              { label: __("Rejected"), value: "Rejected" },
              { label: __("Cancelled"), value: "Cancelled" },
          ],
);

const allRows = computed(() => approvalsInbox.data || []);

const scopedRows = computed(() =>
    allRows.value.filter((row) => {
        if (props.view === "pending" && row.pending !== true) {
            return false;
        }

        if (props.view === "history" && row.pending !== false) {
            return false;
        }

        if (
            typeFilter.value !== "all" &&
            row.doctype !== typeFilter.value
        ) {
            return false;
        }

        return true;
    }),
);

// The validation decision, normalised across doctypes.
function decisionOf(row) {
	if (row.pending) return "pending";
	if (row.doctype === "Expense Claim") return row.approval_status || row.status || "";
	return row.status || "";
}

function periodOf(row) {
	if (row.from_date) return formatDateRange(row.from_date, row.to_date);
	if (row.posting_date) return formatDate(row.posting_date);
	return row.creation ? formatDate(row.creation) : "";
}

// The meaningful date for sorting: leave period, claim posting date, else creation.
function dateOf(row) {
	return row.from_date || row.posting_date || row.creation || "";
}

function daysOf(row) {
	return row.doctype === "Leave Application" && row.total_leave_days != null
		? Number(row.total_leave_days)
		: null;
}

function amountOf(row) {
	return row.doctype === "Expense Claim" && row.total_claimed_amount != null
		? Number(row.total_claimed_amount)
		: null;
}

const filteredRows = computed(() => {
	const term = search.value.trim().toLowerCase();
	let rows = scopedRows.value.filter((row) => {
		if (statusFilter.value !== "all" && decisionOf(row) !== statusFilter.value)
			return false;
		if (!term) return true;
		return [row.employee_name, row.title, row.name, row.doctype].some((value) =>
			String(value || "").toLowerCase().includes(term),
		);
	});

	if (sort.value) {
		const { key, direction } = sort.value;
		const factor = direction === "asc" ? 1 : -1;
		rows = [...rows].sort((a, b) => {
			if (key === "days" || key === "amount") {
				const getter = key === "days" ? daysOf : amountOf;
				const left = getter(a);
				const right = getter(b);
				// Rows without the value sink to the same side in both directions.
				if (left == null || right == null) return (left == null) - (right == null);
				return factor * (left - right);
			}
			const left =
				key === "date" ? dateOf(a) : key === "employee" ? a.employee_name || "" : decisionOf(a);
			const right =
				key === "date" ? dateOf(b) : key === "employee" ? b.employee_name || "" : decisionOf(b);
			return factor * String(left).localeCompare(String(right));
		});
	}
	return rows;
});

const pendingCount = computed(
	() => scopedRows.value.filter((row) => row.pending).length,
);

const isNarrowed = computed(
    () =>
        !!(
            search.value.trim() ||
            typeFilter.value !== "all" ||
            statusFilter.value !== "all" ||
            sort.value
        ),
);

function resetView() {
    search.value = "";
    typeFilter.value = "all";
    statusFilter.value = "all";
    sort.value = null;
}

function toggleSort(key) {
	sort.value =
		sort.value && sort.value.key === key
			? { key, direction: sort.value.direction === "asc" ? "desc" : "asc" }
			: { key, direction: key === "employee" ? "asc" : "desc" };
}

function ariaSort(key) {
	if (!sort.value || sort.value.key !== key) return "none";
	return sort.value.direction === "asc" ? "ascending" : "descending";
}

async function decide(row, approve) {
	busy.value = `${row.doctype}:${row.name}`;
	try {
		const fn = approve ? approveRequest : rejectRequest;
		await fn.submit({ doctype: row.doctype, name: row.name });
		toast.success(approve ? __("Approved") : __("Rejected"));
		approvalsInbox.reload();
	} catch (e) {
		const err = (approve ? approveRequest : rejectRequest).error;
		toast.error(err?.messages?.[0] || __("Action failed"));
	} finally {
		busy.value = "";
	}
}
</script>

<template>
    <div class="space-y-3">
        <!-- Filter approvals by document type. -->
        <div
            class="flex flex-wrap gap-2"
            role="group"
            :aria-label="__('Filter by type')"
        >
            <button
                v-for="opt in typeOptions"
                :key="opt.value"
                type="button"
                class="rounded-full border px-3 py-1.5 text-sm transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                :class="
                    typeFilter === opt.value
                        ? 'border-outline-gray-4 bg-surface-gray-2 text-ink-gray-9 font-medium'
                        : 'border-outline-gray-2 text-ink-gray-5 hover:text-ink-gray-8'
                "
                :aria-pressed="typeFilter === opt.value"
                @click="typeFilter = opt.value"
            >
                {{ opt.label }}
            </button>
        </div>

        <!-- Search and status filters. -->
        <div class="flex items-end gap-2 flex-wrap">
            <div class="w-56">
                <label for="approvals-search" class="sr-only">
                    {{ __("Search this list") }}
                </label>
                <input
                    id="approvals-search"
                    v-model="search"
                    type="search"
                    :placeholder="__('Search…')"
                    class="w-full text-sm text-ink-gray-9 placeholder:text-ink-gray-4 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
                />
            </div>

            <div class="w-48">
                <label
                    for="approvals-status-filter"
                    class="mb-1 block text-xs font-medium text-ink-gray-5"
                >
                    {{ __("Decision") }}
                </label>
                <select
                    id="approvals-status-filter"
                    v-model="statusFilter"
                    class="w-full text-sm text-ink-gray-9 bg-white border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
                >
                    <option
                        v-for="opt in statusOptions"
                        :key="opt.value"
                        :value="opt.value"
                    >
                        {{ opt.label }}
                    </option>
                </select>
            </div>

            <Button v-if="isNarrowed" variant="ghost" @click="resetView">
                {{ __("Reset") }}
            </Button>

            <p class="ml-auto text-xs text-ink-gray-5">
                {{
                    view === "pending"
                        ? pendingCount === 1
                            ? __("{0} request awaiting your decision", [pendingCount])
                            : __("{0} requests awaiting your decision", [pendingCount])
                        : scopedRows.length === 1
                          ? __("{0} item in history", [scopedRows.length])
                          : __("{0} items in history", [scopedRows.length])
                }}
            </p>
        </div>

        <p aria-live="polite" class="sr-only">
            {{
                approvalsInbox.loading
                    ? __("Loading…")
                    : __("{0} records shown", [filteredRows.length])
            }}
        </p>

        <div
            v-if="approvalsInbox.loading && !allRows.length"
            class="py-8 text-center text-ink-gray-5"
        >
            {{ __("Loading…") }}
        </div>

        <AppEmptyState
            v-else-if="!filteredRows.length && isNarrowed"
            icon="lucide-search-x"
            :title="__('No matching records')"
            :description="__('No record matches this search and filters.')"
        >
            <Button variant="subtle" @click="resetView">
                {{ __("Clear search and filters") }}
            </Button>
        </AppEmptyState>

        <AppEmptyState
            v-else-if="!filteredRows.length"
            :icon="view === 'pending' ? 'lucide-inbox' : 'lucide-history'"
            :title="view === 'pending' ? __('All caught up') : __('No history yet')"
            :description="
                view === 'pending'
                    ? __('Nothing is waiting for your approval.')
                    : __('No decided requests match this view.')
            "
        />

        <div
            v-else
            class="overflow-hidden rounded-lg border border-outline-gray-2 bg-white"
        >
            <table class="w-full text-sm">
                <thead>
                    <tr
                        class="border-b border-outline-gray-2 bg-surface-gray-2 text-left text-xs uppercase tracking-wide text-ink-gray-5"
                    >
                        <th scope="col" class="font-medium px-3 py-2">
                            {{ __("Type") }}
                        </th>

                        <th
                            scope="col"
                            class="font-medium"
                            :aria-sort="ariaSort('employee')"
                        >
                            <button
                                type="button"
                                class="flex w-full items-center gap-1 px-3 py-2 text-left uppercase tracking-wide hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                                @click="toggleSort('employee')"
                            >
                                {{ __("Employee") }}
                                <ArrowUp
                                    v-if="sort?.key === 'employee' && sort.direction === 'asc'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                                <ArrowDown
                                    v-else-if="sort?.key === 'employee'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                            </button>
                        </th>

                        <th
                            scope="col"
                            class="font-medium"
                            :aria-sort="ariaSort('date')"
                        >
                            <button
                                type="button"
                                class="flex w-full items-center gap-1 px-3 py-2 text-left uppercase tracking-wide hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                                @click="toggleSort('date')"
                            >
                                {{ __("Period") }}
                                <ArrowUp
                                    v-if="sort?.key === 'date' && sort.direction === 'asc'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                                <ArrowDown
                                    v-else-if="sort?.key === 'date'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                            </button>
                        </th>

                        <th
                            scope="col"
                            class="font-medium"
                            :aria-sort="ariaSort('days')"
                        >
                            <button
                                type="button"
                                class="flex w-full items-center gap-1 px-3 py-2 text-left uppercase tracking-wide hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                                @click="toggleSort('days')"
                            >
                                {{ __("Days") }}
                                <ArrowUp
                                    v-if="sort?.key === 'days' && sort.direction === 'asc'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                                <ArrowDown
                                    v-else-if="sort?.key === 'days'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                            </button>
                        </th>

                        <th
                            scope="col"
                            class="font-medium"
                            :aria-sort="ariaSort('amount')"
                        >
                            <button
                                type="button"
                                class="flex w-full items-center gap-1 px-3 py-2 text-left uppercase tracking-wide hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                                @click="toggleSort('amount')"
                            >
                                {{ __("Amount") }}
                                <ArrowUp
                                    v-if="sort?.key === 'amount' && sort.direction === 'asc'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                                <ArrowDown
                                    v-else-if="sort?.key === 'amount'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                            </button>
                        </th>

                        <th
                            scope="col"
                            class="font-medium"
                            :aria-sort="ariaSort('decision')"
                        >
                            <button
                                type="button"
                                class="flex w-full items-center gap-1 px-3 py-2 text-left uppercase tracking-wide hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                                @click="toggleSort('decision')"
                            >
                                {{ __("Decision") }}
                                <ArrowUp
                                    v-if="sort?.key === 'decision' && sort.direction === 'asc'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                                <ArrowDown
                                    v-else-if="sort?.key === 'decision'"
                                    class="h-3 w-3"
                                    aria-hidden="true"
                                />
                            </button>
                        </th>

                        <th scope="col" class="font-medium px-3 py-2">
                            {{ __("Actions") }}
                        </th>
                    </tr>
                </thead>

                <tbody>
                    <tr
                        v-for="row in filteredRows"
                        :key="`${row.doctype}:${row.name}`"
                        class="border-b border-outline-gray-1 last:border-0"
                    >
                        <td class="px-3 py-2 text-ink-gray-8">
                            <div class="flex items-center gap-2">
                                <BBadge theme="gray" variant="subtle">
                                    {{ __(row.doctype) }}
                                </BBadge>
                                <span v-if="row.title" class="truncate text-sm">
                                    {{ __(row.title) }}
                                </span>
                            </div>
                        </td>

                        <td class="px-3 py-2 text-ink-gray-8">
                            {{ row.employee_name || row.employee }}
                        </td>

                        <td class="px-3 py-2 text-ink-gray-8 whitespace-nowrap">
                            {{ periodOf(row) }}
                        </td>

                        <td class="px-3 py-2 text-ink-gray-8">
                            {{ daysOf(row) != null ? formatNumber(daysOf(row)) : "" }}
                        </td>

                        <td class="px-3 py-2 text-ink-gray-8 whitespace-nowrap">
                            {{ amountOf(row) != null ? formatAmount(amountOf(row), row.currency) : "" }}
                        </td>

                        <td class="px-3 py-2 text-ink-gray-8">
                            <div v-if="row.pending">
                                <BBadge theme="orange" variant="subtle">
                                    {{ __("Pending") }}
                                </BBadge>
                            </div>
                            <div v-else class="flex flex-col gap-0.5">
                                <StatusBadge
                                    :status="row.approval_status || row.status"
                                    :doctype="row.doctype"
                                />
                                <!-- Expense Claim status may reflect accounting, not approval. -->
                                <span
                                    v-if="row.doctype === 'Expense Claim' && row.status && row.status !== row.approval_status"
                                    class="text-xs text-ink-gray-5"
                                >
                                    {{ __(row.status) }}
                                </span>
                            </div>
                        </td>

                        <td class="px-3 py-2">
                            <div class="flex items-center gap-1.5">
                                <template v-if="view === 'pending' && row.pending === true">
                                    <Button
                                        theme="green"
                                        variant="subtle"
                                        :loading="busy === `${row.doctype}:${row.name}`"
                                        @click="decide(row, true)"
                                    >
                                        <template #prefix>
                                            <Check class="h-4 w-4" />
                                        </template>
                                        {{ __("Approve") }}
                                    </Button>

                                    <Button
                                        theme="red"
                                        variant="subtle"
                                        :loading="busy === `${row.doctype}:${row.name}`"
                                        @click="decide(row, false)"
                                    >
                                        <template #prefix>
                                            <X class="h-4 w-4" />
                                        </template>
                                        {{ __("Reject") }}
                                    </Button>
                                </template>

                                <Button
                                    :link="row.route"
                                    variant="ghost"
                                    :aria-label="__('Open in desk')"
                                >
                                    <ExternalLink class="h-4 w-4 text-ink-gray-4" />
                                </Button>
                            </div>
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>
</template>
