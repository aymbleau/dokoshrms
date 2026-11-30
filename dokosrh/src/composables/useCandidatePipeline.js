import { computed, ref, watch } from "vue";
import { call, createResource } from "frappe-ui";

export function useCandidatePipeline(dashboard) {
	const pipelineResource = createResource({
		url: dashboard.widgets?.find((widget) => widget.type === "pipeline")?.resource,
		auto: true,
	});

	const localColumns = ref([]);
	watch(
		() => pipelineResource.data?.pipeline,
		(pipeline) => {
			localColumns.value = (pipeline || []).map((column) => ({
				...column,
				applicants: [...(column.applicants || [])],
			}));
		},
		{ immediate: true },
	);

	const search = ref("");
	const jobFilter = ref("");
	const jobTitles = computed(() => {
		const all = localColumns.value.flatMap(
			(column) => column.applicants?.map((applicant) => applicant.job_title) || [],
		);
		return [...new Set(all.filter(Boolean))].sort();
	});

	const filteredColumns = computed(() => {
		const term = search.value.trim().toLowerCase();
		return localColumns.value.map((column) => ({
			...column,
			applicants: column.applicants.filter((applicant) => {
				const name = applicant.applicant_name?.toLowerCase() || "";
				const matchesSearch = !term || name.includes(term);
				const matchesJob = !jobFilter.value || applicant.job_title === jobFilter.value;
				return matchesSearch && matchesJob;
			}),
		}));
	});

	const isFiltered = computed(() => !!(search.value.trim() || jobFilter.value));
	function resetFilters() {
		search.value = "";
		jobFilter.value = "";
	}

	function getTotalApplicants(status) {
		const column = localColumns.value.find((item) => item.status === status);
		return column?.applicants?.length || 0;
	}

	function getVisibleApplicants(status) {
		const column = filteredColumns.value.find((item) => item.status === status);
		return column?.applicants?.length || 0;
	}

	function getColumnCountLabel(status) {
		const visible = getVisibleApplicants(status);
		const total = getTotalApplicants(status);
		return isFiltered.value && visible !== total ? `${visible} / ${total}` : total;
	}

	const dragging = ref(null);
	const dragOverStatus = ref(null);
	const moveError = ref("");
	const moveAnnouncement = ref("");

	function onDragStart(applicant, fromStatus) {
		moveError.value = "";
		moveAnnouncement.value = "";
		dragging.value = { applicant, fromStage: fromStatus };
	}

	function onDragEnd() {
		dragging.value = null;
		dragOverStatus.value = null;
	}

	const scheduleInterviewDialog = ref({ show: false, applicant: null, fromStage: null });
	const sendOfferDialog = ref({ show: false, applicant: null, fromStage: null });

	function openActionDialog(action, applicant, fromStage) {
		moveError.value = "";
		if (action === "scheduleInterview") {
			scheduleInterviewDialog.value = { show: true, applicant, fromStage };
			return;
		}
		if (action === "sendOffer") {
			sendOfferDialog.value = { show: true, applicant, fromStage };
			return;
		}
		console.warn("Unknown Kanban action:", action);
	}

	const columnConfig = {
		to_qualify: { dragTarget: "status", value: "Open" },
		interview_to_schedule: { dragTarget: "status", value: "Shortlisted" },
		interviews_in_progress: { dragTarget: "action", action: "scheduleInterview" },
		ready_for_offer: { dragTarget: "readonly" },
		offer_sent: { dragTarget: "action", action: "sendOffer" },
		offer_accepted: { dragTarget: "readonly" },
		onboarding: { dragTarget: "readonly" },
		hold: { dragTarget: "status", value: "Hold" },
		rejected: { dragTarget: "status", value: "Rejected" },
	};
	const movableStatuses = Object.entries(columnConfig)
		.filter(([, config]) => config.dragTarget !== "readonly")
		.map(([status]) => status);

	function requestApplicantMove(applicant, fromStage, toStage, toLabel = toStage) {
		if (!applicant || fromStage === toStage) return;
		moveError.value = "";
		moveAnnouncement.value = "";
		const config = columnConfig[toStage];
		if (!config) {
			console.warn("Kanban: no drag configuration for column", toStage);
			return;
		}
		if (config.dragTarget === "readonly") {
			moveError.value = __(
				"{0} moves into this column automatically and cannot be moved manually.",
				[applicant.applicant_name],
			);
			return;
		}
		if (config.dragTarget === "action") {
			openActionDialog(config.action, applicant, fromStage);
			return;
		}
		moveApplicantStatus(applicant, fromStage, toStage, config.value, toLabel);
	}

	function onDragOver(status) {
		if (dragging.value) dragOverStatus.value = status;
	}

	function onDragLeave(status) {
		if (dragOverStatus.value === status) dragOverStatus.value = null;
	}

	function onDrop(toStatus, toLabel = toStatus) {
		dragOverStatus.value = null;
		if (!dragging.value) return;

		const { applicant, fromStage } = dragging.value;
		dragging.value = null;
		requestApplicantMove(applicant, fromStage, toStatus, toLabel);
	}

	async function moveApplicantStatus(applicant, fromStage, toStage, newStatus, toLabel) {
		moveError.value = "";
		const from = localColumns.value.find((column) => column.status === fromStage);
		const to = localColumns.value.find((column) => column.status === toStage);
		if (!from || !to) {
			console.warn("Kanban: column not found", {
				fromStage,
				toStage,
				availableColumns: localColumns.value.map((column) => column.status),
			});
			return;
		}

		const originalStatus = applicant.status;
		from.applicants = from.applicants.filter((item) => item.name !== applicant.name);
		to.applicants = [{ ...applicant, status: newStatus }, ...to.applicants];

		try {
			await call("frappe.client.set_value", {
				doctype: "Job Applicant",
				name: applicant.name,
				fieldname: { status: newStatus },
			});
			await pipelineResource.reload();
			moveAnnouncement.value = __("{0} moved to {1}.", [applicant.applicant_name, toLabel]);
		} catch (error) {
			to.applicants = to.applicants.filter((item) => item.name !== applicant.name);
			from.applicants = [{ ...applicant, status: originalStatus }, ...from.applicants];
			moveError.value = __("Could not update {0}'s status", [applicant.applicant_name]);
			moveAnnouncement.value = moveError.value;
			console.error("Could not update applicant status:", error);
		}
	}

	async function onInterviewScheduled() {
		const applicantName = scheduleInterviewDialog.value.applicant?.applicant_name;
		scheduleInterviewDialog.value = { show: false, applicant: null, fromStage: null };
		await pipelineResource.reload();
		if (applicantName) {
			moveAnnouncement.value = __("Interview scheduled for {0}.", [applicantName]);
		}
	}

	async function onOfferSent() {
		const applicantName = sendOfferDialog.value.applicant?.applicant_name;
		sendOfferDialog.value = { show: false, applicant: null, fromStage: null };
		await pipelineResource.reload();
		if (applicantName) moveAnnouncement.value = __("Offer sent to {0}.", [applicantName]);
	}

	function closeScheduleInterviewDialog() {
		scheduleInterviewDialog.value = { show: false, applicant: null, fromStage: null };
	}

	function closeSendOfferDialog() {
		sendOfferDialog.value = { show: false, applicant: null, fromStage: null };
	}

	return {
		pipelineResource,
		localColumns,
		search,
		jobFilter,
		jobTitles,
		filteredColumns,
		isFiltered,
		resetFilters,
		getTotalApplicants,
		getColumnCountLabel,
		movableStatuses,
		dragOverStatus,
		moveError,
		moveAnnouncement,
		onDragStart,
		onDragEnd,
		onDragOver,
		onDragLeave,
		onDrop,
		requestApplicantMove,
		scheduleInterviewDialog,
		sendOfferDialog,
		onInterviewScheduled,
		onOfferSent,
		closeScheduleInterviewDialog,
		closeSendOfferDialog,
	};
}
