<template>
	<section class="manager-leave-calendar">
		<!-- Filtres -->
		<div class="mb-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
			<div>
				<label class="block text-sm font-medium text-ink-gray-7 mb-1">
					{{ __("Employé") }}
				</label>
				<select
					class="shadow-sm bg-surface-gray-2 rounded border border-border-gray-300 text-sm focus:border-primary-500 focus:ring-primary-500 block w-full px-3 py-2 bg-white focus:outline-none"
					v-model="employeeFilter"
					@change="applyFilters"
				>
					<option value="">{{ __("Tous") }}</option>
					<option
						v-for="opt in employeesOptions"
						:key="opt.value"
						:value="opt.value"
					>
						{{ opt.label }}
					</option>
				</select>
			</div>

			<div>
				<label class="block text-sm font-medium text-ink-gray-7 mb-1">
					{{ __("Type de congé") }}
				</label>
				<select
					class="shadow-sm bg-surface-gray-2 rounded border border-border-gray-300 text-sm focus:border-primary-500 focus:ring-primary-500 block w-full px-3 py-2 bg-white focus:outline-none"
					v-model="leaveTypeFilter"
					@change="applyFilters"
				>
					<option value="">{{ __("Tous") }}</option>
					<option
						v-for="opt in leaveTypesOptions"
						:key="opt.value"
						:value="opt.value"
					>
						{{ opt.label }}
					</option>
				</select>
			</div>

			<div>
				<label class="block text-sm font-medium text-ink-gray-7 mb-1">
					{{ __("Période") }}
				</label>
				<div class="flex items-center gap-2">
					<button
						type="button"
						class="rounded border border-border-gray-300 px-3 py-1.5 text-xs text-ink-gray-7 hover:bg-primary-500 hover:text-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-500"
						@click="goToCurrent"
					>
						{{ __("Aujourd'hui") }}
					</button>
					<input
						type="date"
						class="shadow-sm rounded border border-border-gray-300 px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
						:v-model="currentPeriod"
						@change="leaveCalendarResource.reload"
					/>
				</div>
			</div>
		</div>

		<!-- État loading -->
		<div
			v-if="loading"
			class="py-12 text-center text-ink-gray-5"
		>
			{{ __("Chargement…") }}
		</div>

		<!-- État error -->
		<div
			v-if="error"
			class="py-6 text-center text-ink-red-6"
		>
			{{ __("Erreur") }}
			<span class="font-medium">{{ error.message || "" }}</span>
		</div>

		<!-- État vide (après chargement) -->
		<div
			v-else-if="!loading && rawLeaves.length === 0"
			class="py-12 text-center text-ink-gray-5"
		>
			{{ __("Aucun congé approuvé") }}
			<p class="mt-2 text-sm">{{ __("Aucun congé n'est approuvé pour le moment.") }}</p>
		</div>

		<!-- Calendrier -->
		<div
			v-else
			class="mt-4"
			:class="viewMode === 'month' ? 'grid' : 'grid grid-cols-7'"
		>

			<!-- En-tête navigation -->
			<div class="mb-4 flex items-center justify-between">
				<div class="text-sm text-ink-gray-5">
					<span v-if="viewMode === 'month'">
						{{ currentPeriod.format("MMMM YYYY", "fr") }}
					</span>
					<span v-else>
						{{ currentPeriod.format("W [semaine] YYYY", "fr") }}
					</span>
				</div>

				<div class="flex gap-2">
					<button
						type="button"
						class="rounded-md p-1.5 text-ink-gray-5 hover:text-ink-gray-7 focus:outline-none focus:ring-2 focus:ring-primary-500"
						@click="viewMode === 'month' ? prevMonth : prevWeek"
						:disabled="viewMode === 'month' && currentPeriod.value.startOf('month').isSame(dayjs().startOf('month'), 'month')"
					>
						<ChevronLeft />
					</button>

					<button
						type="button"
						class="rounded-md p-1.5 text-ink-gray-5 hover:text-ink-gray-7 focus:outline-none focus:ring-2 focus:ring-primary-500"
						@click="viewMode === 'month' ? nextMonth : nextWeek"
					>
						<ChevronRight />
					</button>

					<button
						type="button"
						class="rounded-md p-1.5 text-ink-gray-5 hover:text-ink-gray-7 focus:outline-none focus:ring-2 focus:ring-primary-500"
						@click="goToCurrent"
					>
						<Calendar class="h-4 w-4" />
					</button>
				</div>
			</div>

			<!-- Vue mois -->
			<div v-if="viewMode === 'month'" class="grid grid-cols-7 gap-1">
				<!-- En-tête jours -->
				<div
					v-for="dow in ['Dim', 'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam']"
					:key="dow"
					class="text-xs text-ink-gray-5 font-medium text-center py-2"
				>
					{{ __(dow) }}
				</div>

				<!-- Jours du mois -->
				<div
					v-for="dateKey in getMonthDays()"
					:key="dateKey"
					class="relative rounded bg-white"
				>
					<span
						class="block text-xs text-ink-gray-5"
						:class="dayClasses(dateKey, leavesByDay[dateKey][0])"
					>
						{{ dayjs(dateKey).format("D") }}
					</span>

					<!-- Badges/événements pour ce jour -->
					<div
						v-if="leavesByDay[dateKey] && leavesByDay[dateKey].length > 0"
						class="absolute bottom-0 left-0 right-0 -mt-1 flex flex-wrap gap-1"
					>
						<span
							v-for="(leave, li) in leavesByDay[dateKey]"
							:key="li"
							class="text-xxs font-medium text-ink-gray-7"
							title="__('{0}: {1}', [leave.employee_name, leave.leave_type])"
						>
							{{ __(leave.leave_type) }}
						</span>
						<span
							v-if="leavesByDay[dateKey].length > 1"
							class="text-xxs text-ink-gray-4"
							>+{{ leavesByDay[dateKey].length - 1 }}
						</span>
					</div>
				</div>
			</div>

			<!-- Vue semaine -->
			<div v-else class="grid grid-cols-7 gap-1">
				<!-- En-tête jours semaine -->
				<div
					v-for="dow in ['Dim', 'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam']"
					:key="dow"
					class="text-xs text-ink-gray-5 font-medium text-center py-2"
				>
					{{ __(dow) }}
				</div>

				<!-- Semaine en cours -->
				<div
					v-for="weekKey in getWeekDays()"
					:key="weekKey"
					class="relative rounded bg-white"
				>
					<span
						class="block text-xs font-medium text-ink-gray-8"
					>
						{{ weekKey.format("MMM D") }}
					</span>

					<!-- Badges/événements pour chaque jour de la semaine -->
					<div
						v-for="dateKey in weekKeyDays(weekKey)"
						:key="dateKey"
						class="absolute bottom-0 left-0 right-0 -mt-1 flex flex-col gap-1 px-1"
					>
						<span
							v-for="(leave, li) in leavesByDay[dateKey] || []"
							:key="li"
							class="text-xxs font-medium text-ink-gray-7 truncate max-w-xs"
							title="__('{0}: {1} → {2}', [leave.employee_name, leave.from_date, leave.to_date])"
						>
							{{ __(leave.leave_type) }}
						</span>
						<span
							v-if="leavesByDay[dateKey] && leavesByDay[dateKey].length > 1"
							class="text-xxs text-ink-gray-4 align-self-end"
							>+{{ leavesByDay[dateKey].length - 1 }}
						</span>
					</div>
				</div>
			</div>
		</div>
	</section>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import { Button, toast } from "frappe-ui";
import dayjs from "@/utils/dayjs";
import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight, Calendar } from "lucide-vue-next";
import { BBadge } from "dokos-ui";

import { formatDateRange } from "@/utils/format";



const router = useRouter();

/* ========================================================================== */
/* Resources                                                                  */
/* ========================================================================== */

const leaveCalendarResource = createResource({
	url: "hrms.api.get_team_leave_calendar",
	auto: true,
	makeParams() {
		const today = dayjs();
		return {
			manager: session.isManager ? session.employee?.name : undefined,
			from_date: today.subtract(30, "day").format("YYYY-MM-DD"),
			to_date: today.format("YYYY-MM-DD"),
		};
	},
	onSuccess() {
		loading.value = false;
	},
	onError(error) {
		toast.error(error?.messages?.[0] || __("Erreur lors du chargement"));
		loading.value = false;
	},
});

/* ========================================================================== */
/* State reactive                                                             */
/* ========================================================================== */

const loading = ref(true);
const error = ref(null);

const viewMode = ref("month"); // "month" | "week"
const currentPeriod = ref(dayjs()); // month ou semaine courante

const employeeFilter = ref("");
const leaveTypeFilter = ref("");

/* ========================================================================== */
/* Computed : données transformées                                              */
/* ========================================================================== */

const rawLeaves = computed(() => leaveCalendarResource.data || []);
const employeesOptions = computed(() => {
	const all = [];
	if (rawLeaves.value) {
		const seen = new Set();
		for (const leave of rawLeaves.value) {
			if (leave.employee_name && !seen.has(leave.employee_name)) {
				all.push({ value: leave.employee_name, label: leave.employee_name });
				seen.add(leave.employee_name);
			}
		}
	}
	return all.sort((a, b) => a.label.localeCompare(b.label));
});
const leaveTypesOptions = computed(() => {
	const all = [];
	const seen = new Set();
	if (rawLeaves.value) {
		for (const leave of rawLeaves.value) {
			if (leave.leave_type && !seen.has(leave.leave_type)) {
				all.push({ value: leave.leave_type, label: leave.leave_type });
				seen.add(leave.leave_type);
			}
		}
	}
	return all.sort((a, b) => a.label.localeCompare(b.label));
});

/* -- leavesByDay : structure pour les chevauchements --
    leavesByDay["YYYY-MM-DD"] = [{ leave }, { leave }, ...]
*/
const leavesByDay = computed(() => {
	const map = {};
	if (!rawLeaves.value) return map;

	for (const leave of rawLeaves.value) {
		const start = dayjs(leave.from_date);
		const end = dayjs(leave.to_date);
		let cursor = start;
		while (cursor.isSameOrBefore(end, "day")) {
			const key = cursor.format("YYYY-MM-DD");
			if (!map[key]) map[key] = [];
			map[key].push(leave);
			cursor = cursor.add(1, "day");
		}
	}
	return map;
});

/* ========================================================================== */
/* Helper : get days in month                                                   */
/* ========================================================================== */

function getMonthDays() {
	const year = currentPeriod.value.year();
	const month = currentPeriod.value.month() + 1; // dayjs month 0-11
	return getDaysInMonth(year, month);
}

/* Helper : get days in week (7 jours starting from currentPeriod) */
function getWeekDays() {
	// Retourne 7 dates starting from Monday of the week containing currentPeriod
	const first = currentPeriod.clone().startOf("week"); // Lundi
	const days = [];
	for (let i = 0; i < 7; i++) {
		days.push(first.clone().add(i, "day"));
	}
	return days;
}

/* Helper : get les 7 jours d'une semaine starting from une date */
function weekKeyDays(weekStart) {
	// weekStart est le Lundi, retourne les 7 dates
	const days = [];
	for (let i = 0; i < 7; i++) {
		days.push(weekStart.clone().add(i, "day").format("YYYY-MM-DD"));
	}
	return days;
}

/* ========================================================================== */
/* Helper : get CSS classes for a day cell                                      */
/* ========================================================================== */

function dayClasses(dayKey, leave) {
	const classes = ["px-2 py-1 text-xs"];

	const leaveStart = dayjs(leave.from_date);
	const leaveEnd = dayjs(leave.to_date);
	const day = dayjs(dayKey);

	const coversDay = day.isSameOrAfter(leaveStart, "day") && day.isSameOrBefore(leaveEnd, "day");

	if (coversDay) {
		if (leave.status === "Approved") {
			classes.push("bg-surface-gray-1 text-ink-gray-8");
		} else {
			classes.push("bg-surface-gray-2 text-ink-gray-6");
		}
		const relDay = day.day() - leaveStart.day() + 1;
		const totalDays = leaveEnd.diff(leaveStart, "day") + 1;
		if (relDay === 1) classes.push("border-l-2 border-green-500");
		else if (relDay === totalDays) {
			classes.push("border-r-2 border-green-500");
		} else {
			classes.push("border-green-200");
		}
		classes.push("relative");
	} else {
		classes.push("hover:bg-surface-gray-1");
	}

	return classes;
}

/* ========================================================================== */
/* Méthodes                                                                     */
/* ========================================================================== */

function prevMonth() {
	currentPeriod.value = currentPeriod.value.subtract(1, "month");
	leaveCalendarResource.reload();
}

function nextMonth() {
	currentPeriod.value = currentPeriod.value.add(1, "month");
	leaveCalendarResource.reload();
}

function prevWeek() {
	currentPeriod.value = currentPeriod.value.subtract(1, "week");
	leaveCalendarResource.reload();
}

function nextWeek() {
	currentPeriod.value = currentPeriod.value.add(1, "week");
	leaveCalendarResource.reload();
}

function goToCurrent() {
	currentPeriod.value = dayjs();
	leaveCalendarResource.reload();
}

function applyFilters() {
	leaveCalendarResource.reload();
}
</script>