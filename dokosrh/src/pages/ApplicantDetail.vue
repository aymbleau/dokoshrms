<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
    createResource,
    frappeRequest,
    FileUploader,
    FormControl,
} from "frappe-ui";
import {
    Mail,
    Briefcase,
    CalendarClock,
    CheckCircle2,
    Circle,
    FileText,
    FilePlus2,
    ExternalLink,
    Upload,
    Plus,
} from "lucide-vue-next";

import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute } from "@/utils/recordRoute";

const route = useRoute();
const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Applicant                                                                  */
/* -------------------------------------------------------------------------- */

const applicant = createResource({
    url: "frappe.client.get",
    params: {
        doctype: "Job Applicant",
        name: route.params.name,
    },
    auto: true,
});

/* -------------------------------------------------------------------------- */
/* Applicant status                                                           */
/* -------------------------------------------------------------------------- */

const applicantStatusOptions = [
    {
        value: "Open",
        label: __("À qualifier"),
    },
    {
        value: "Replied",
        label: __("Réponse reçue"),
    },
    {
        value: "Shortlisted",
        label: __("Présélectionné"),
    },
    {
        value: "Rejected",
        label: __("Refusé"),
    },
    {
        value: "Hold",
        label: __("En attente"),
    },
    {
        value: "Accepted",
        label: __("Accepté"),
    },
];

const selectedApplicantStatus = ref("");
const savingApplicantStatus = ref(false);
const applicantStatusError = ref("");
const applicantStatusSuccess = ref(false);

watch(
    () => applicant.data?.status,
    (status) => {
        if (status) {
            selectedApplicantStatus.value = status;
        }
    },
    {
        immediate: true,
    },
);

async function saveApplicantStatus() {
    if (!applicant.data?.name) {
        return;
    }

    if (!selectedApplicantStatus.value) {
        return;
    }

    if (selectedApplicantStatus.value === applicant.data.status) {
        return;
    }

    savingApplicantStatus.value = true;
    applicantStatusError.value = "";
    applicantStatusSuccess.value = false;

    try {
        await frappeRequest({
            url: "frappe.client.set_value",
            params: {
                doctype: "Job Applicant",
                name: applicant.data.name,
                fieldname: "status",
                value: selectedApplicantStatus.value,
            },
        });

        await applicant.reload();

        applicantStatusSuccess.value = true;

        window.setTimeout(() => {
            applicantStatusSuccess.value = false;
        }, 2500);
    } catch (error) {
        console.error("Applicant status update failed:", error);

        applicantStatusError.value =
            error?.message || __("Unable to update applicant status.");

        selectedApplicantStatus.value = applicant.data.status;
    } finally {
        savingApplicantStatus.value = false;
    }
}

/* -------------------------------------------------------------------------- */
/* Interviews                                                                 */
/* -------------------------------------------------------------------------- */

const interviews = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Interview",
        fields: [
            "name",
            "interview_type",
            "job_applicant",
            "job_opening",
            "designation",
            "scheduled_on",
            "from_time",
            "to_time",
            "status",
        ],
        filters: {
            job_applicant: route.params.name,
        },
        order_by: "scheduled_on asc, from_time asc",
        limit_page_length: 100,
    },
    auto: true,
});

/* -------------------------------------------------------------------------- */
/* Interview types                                                             */
/* -------------------------------------------------------------------------- */

const interviewTypes = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Interview Type",
        fields: ["name"],
        order_by: "name asc",
        limit_page_length: 100,
    },
    auto: true,
});

const interviewTypeOptions = computed(() => {
    return (interviewTypes.data || []).map((item) => ({
        value: item.name,
        label: item.name,
    }));
});

/* -------------------------------------------------------------------------- */
/* Schedule interview                                                         */
/* -------------------------------------------------------------------------- */

const showScheduleInterview = ref(false);
const schedulingInterview = ref(false);
const scheduleInterviewError = ref("");

const scheduleForm = ref({
    interview_type: "",
    scheduled_on: "",
    from_time: "",
    to_time: "",
});

function openScheduleInterview() {
    scheduleInterviewError.value = "";

    scheduleForm.value = {
        interview_type: interviewTypeOptions.value[0]?.value || "",
        scheduled_on: getTodayDate(),
        from_time: "09:00",
        to_time: "10:00",
    };

    showScheduleInterview.value = true;
}

function closeScheduleInterview() {
    if (schedulingInterview.value) {
        return;
    }

    showScheduleInterview.value = false;
    scheduleInterviewError.value = "";
}

function getTodayDate() {
    const date = new Date();

    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}

async function scheduleInterview() {
    scheduleInterviewError.value = "";

    if (!scheduleForm.value.interview_type) {
        scheduleInterviewError.value = __(
            "Please select an interview type.",
        );
        return;
    }

    if (!scheduleForm.value.scheduled_on) {
        scheduleInterviewError.value = __("Please select a date.");
        return;
    }

    if (!scheduleForm.value.from_time) {
        scheduleInterviewError.value = __(
            "Please select a start time.",
        );
        return;
    }

    if (!scheduleForm.value.to_time) {
        scheduleInterviewError.value = __(
            "Please select an end time.",
        );
        return;
    }

    if (scheduleForm.value.to_time <= scheduleForm.value.from_time) {
        scheduleInterviewError.value = __(
            "The end time must be after the start time.",
        );
        return;
    }

    schedulingInterview.value = true;

    try {
        const doc = {
            doctype: "Interview",
            interview_type: scheduleForm.value.interview_type,
            job_applicant: applicant.data.name,
            job_opening: applicant.data.job_title || null,
            designation: applicant.data.designation || null,
            status: "Pending",
            scheduled_on: scheduleForm.value.scheduled_on,
            from_time: scheduleForm.value.from_time,
            to_time: scheduleForm.value.to_time,
        };

        await frappeRequest({
            url: "frappe.client.insert",
            params: {
                doc: JSON.stringify(doc),
            },
        });

        await interviews.reload();

        showScheduleInterview.value = false;
        scheduleInterviewError.value = "";
    } catch (error) {
        console.error("Interview scheduling failed:", error);

        scheduleInterviewError.value =
            error?.message || __("Unable to schedule the interview.");
    } finally {
        schedulingInterview.value = false;
    }
}

/* -------------------------------------------------------------------------- */
/* Offer                                                                      */
/* -------------------------------------------------------------------------- */

const offer = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Job Offer",
        fields: ["name", "status", "offer_date"],
        filters: {
            job_applicant: route.params.name,
        },
        order_by: "offer_date desc",
        limit_page_length: 1,
    },
    auto: true,
});

const latestOffer = computed(() => {
    return offer.data?.[0] || null;
});

/* -------------------------------------------------------------------------- */
/* Onboarding                                                                 */
/* -------------------------------------------------------------------------- */

const onboarding = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Employee Onboarding",
        fields: [
            "name",
            "employee",
            "employee_name",
            "boarding_status",
            "date_of_joining",
            "boarding_begins_on",
        ],
        filters: {
            job_applicant: route.params.name,
            docstatus: ["!=", 2],
        },
        limit_page_length: 1,
    },
    auto: true,
});

const onboardingDetail = createResource({
    url: "hrms.api.dokosrh.get_applicant_onboarding",
    params: {
        name: null,
    },
});

watch(
    () => onboarding.data,
    (data) => {
        const name = data?.[0]?.name;

        if (!name) {
            return;
        }

        onboardingDetail.update({
            params: {
                name,
            },
        });

        onboardingDetail.reload();
    },
    {
        immediate: true,
    },
);

const currentOnboarding = computed(() => {
    return onboardingDetail.data || null;
});

const onboardingTasks = computed(() => {
    return onboardingDetail.data?.activities || [];
});

const completedTasks = computed(() => {
    return onboardingTasks.value.filter(
        (task) => task.status === "Completed",
    ).length;
});

const totalTasks = computed(() => {
    return onboardingTasks.value.length;
});

const onboardingProgress = computed(() => {
    if (!totalTasks.value) {
        return 0;
    }

    return Math.round(
        (completedTasks.value / totalTasks.value) * 100,
    );
});

/* -------------------------------------------------------------------------- */
/* Next interview                                                             */
/* -------------------------------------------------------------------------- */

const nextInterview = computed(() => {
    const now = new Date();

    return (
        interviews.data?.find(
            (interview) =>
                interview.scheduled_on &&
                new Date(
                    `${interview.scheduled_on}T${
                        interview.from_time || "00:00:00"
                    }`,
                ) >= now &&
                interview.status !== "Cleared" &&
                interview.status !== "Cancelled",
        ) || null
    );
});

/* -------------------------------------------------------------------------- */
/* Applicant documents                                                        */
/* -------------------------------------------------------------------------- */

const documentsResource = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "File",
        fields: [
            "name",
            "file_name",
            "file_url",
            "is_private",
            "document_type",
            "creation",
            "modified",
        ],
        filters: {
            attached_to_doctype: "Job Applicant",
            attached_to_name: route.params.name,
        },
        order_by: "modified desc",
        limit_page_length: 100,
    },
    auto: true,
});

const documents = computed(() => {
    return documentsResource.data || [];
});

const resumeAttachment = computed(() => {
    return applicant.data?.resume_attachment || null;
});

const resumeDocument = computed(() => {
    if (!resumeAttachment.value) {
        return null;
    }

    return {
        name: "resume_attachment",
        file_name:
            resumeAttachment.value.split("/").pop() || __("Resume"),
        file_url: resumeAttachment.value,
        document_type: "Resume",
        is_resume: true,
    };
});

const displayedDocuments = computed(() => {
    const result = [...documents.value];

    if (
        resumeDocument.value &&
        !result.some(
            (document) =>
                document.file_url === resumeDocument.value.file_url,
        )
    ) {
        result.unshift(resumeDocument.value);
    }

    return result;
});

/* -------------------------------------------------------------------------- */
/* Document upload                                                            */
/* -------------------------------------------------------------------------- */

const showDocumentUpload = ref(false);
const selectedDocumentType = ref("Other");
const uploadError = ref("");

const documentTypes = [
    { value: "Resume", label: __("CV") },
    {
        value: "Offer",
        label: __("Proposition d'embauche"),
    },
    {
        value: "Contract",
        label: __("Contrat"),
    },
    {
        value: "Other",
        label: __("Autre document"),
    },
];

function openDocumentUpload(type = "Other") {
    selectedDocumentType.value = type;
    uploadError.value = "";
    showDocumentUpload.value = true;
}

function closeDocumentUpload() {
    showDocumentUpload.value = false;
    uploadError.value = "";
}

async function onDocumentUploaded(file) {
    uploadError.value = "";

    try {
        if (file?.name) {
            await frappeRequest({
                url: "frappe.client.set_value",
                params: {
                    doctype: "File",
                    name: file.name,
                    fieldname: "document_type",
                    value: selectedDocumentType.value,
                },
            });
        }

        if (
            selectedDocumentType.value === "Resume" &&
            file?.file_url
        ) {
            await frappeRequest({
                url: "frappe.client.set_value",
                params: {
                    doctype: "Job Applicant",
                    name: applicant.data.name,
                    fieldname: "resume_attachment",
                    value: file.file_url,
                },
            });

            await applicant.reload();
        }

        await documentsResource.reload();

        showDocumentUpload.value = false;
    } catch (error) {
        console.error(
            "Candidate document upload failed:",
            error,
        );

        uploadError.value =
            error?.message || __("Unable to upload document");
    }
}

function onDocumentUploadError(error) {
    console.error(
        "Candidate document upload failed:",
        error,
    );

    uploadError.value =
        error?.message || __("Unable to upload document");
}

/* -------------------------------------------------------------------------- */
/* Helpers                                                                    */
/* -------------------------------------------------------------------------- */

function initials(name) {
    if (!name) {
        return "?";
    }

    return name
        .split(" ")
        .map((part) => part[0])
        .slice(0, 2)
        .join("")
        .toUpperCase();
}

function formatWhen(value) {
    if (!value) {
        return "";
    }

    return new Date(value).toLocaleString(undefined, {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });
}

function formatInterviewTime(interview) {
    if (!interview.from_time) {
        return formatWhen(interview.scheduled_on);
    }

    return `${formatWhen(interview.scheduled_on)} · ${
        interview.from_time
    }${interview.to_time ? ` – ${interview.to_time}` : ""}`;
}

const documentTypeLabels = {
    Resume: __("CV"),
    Offer: __("Proposition d'embauche"),
    Contract: __("Contrat"),
    Other: __("Document"),
};

function formatDocumentType(document) {
    if (
        document.document_type &&
        documentTypeLabels[document.document_type]
    ) {
        return documentTypeLabels[document.document_type];
    }

    if (document.is_resume) {
        return __("CV");
    }

    const name = String(
        document.file_name || "",
    ).toLowerCase();

    if (
        name.includes("offre") ||
        name.includes("offer") ||
        name.includes("proposition")
    ) {
        return __("Proposition d'embauche");
    }

    if (
        name.includes("contrat") ||
        name.includes("contract")
    ) {
        return __("Contrat");
    }

    if (
        name.includes("cv") ||
        name.includes("resume")
    ) {
        return __("CV");
    }

    return __("Document");
}

function documentBadgeTheme(document) {
    const type =
        document.document_type ||
        (document.is_resume ? "Resume" : null);

    switch (type) {
        case "Resume":
            return "blue";

        case "Offer":
            return "orange";

        case "Contract":
            return "green";

        default:
            return "gray";
    }
}

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

function openOnboarding() {
    if (!currentOnboarding.value) {
        return;
    }

    router.push({
        name: "OnboardingDetail",
        params: {
            name: currentOnboarding.value.name,
        },
    });
}

function backToRecruitment() {
    router.push({
        name: "Recruitment",
        params: {
            tab: "applicants",
        },
    });
}

function openInterview(interview) {
    if (!interview?.name) {
        return;
    }

    router.push(
        detailRoute("Interview", interview.name),
    );
}
</script>

<template>
    <BPage>
        <BHeader :title="__('Applicant')">
            <template #actions>
                <Button
                    variant="subtle"
                    @click="backToRecruitment"
                >
                    {{ __("Back to Applicants") }}
                </Button>
            </template>
        </BHeader>

        <div
            v-if="applicant.loading && !applicant.data"
            class="py-12 text-center text-ink-gray-5"
        >
            {{ __("Loading…") }}
        </div>

        <div
            v-else-if="applicant.data"
            data-area="recruitment"
            class="space-y-4 p-4"
        >
            <!-- ============================================================= -->
            <!-- Candidate header                                               -->
            <!-- ============================================================= -->

            <div
                class="rounded-xl border border-outline-gray-2 bg-white p-5"
            >
                <div
                    class="flex flex-wrap items-start justify-between gap-4"
                >
                    <div class="flex items-center gap-4">
                        <div
                            class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-lg font-semibold text-ink-gray-8"
                        >
                            {{
                                initials(
                                    applicant.data
                                        .applicant_name,
                                )
                            }}
                        </div>

                        <div>
                            <h1
                                class="text-xl font-semibold text-ink-gray-9"
                            >
                                {{
                                    applicant.data
                                        .applicant_name
                                }}
                            </h1>

                            <p
                                class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5"
                            >
                                <Mail class="h-3.5 w-3.5" />
                                {{
                                    applicant.data
                                        .email_id
                                }}
                            </p>

                            <p
                                class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5"
                            >
                                <Briefcase
                                    class="h-3.5 w-3.5"
                                />
                                {{
                                    applicant.data
                                        .job_title
                                }}
                            </p>
                        </div>
                    </div>

                    <StatusBadge
                        :status="applicant.data.status"
                    />
                </div>

                <!-- Applicant status -->

                <div
                    class="mt-5 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4"
                >
                    <div
                        class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"
                    >
                        <div class="min-w-0 flex-1">
                            <p
                                class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5"
                            >
                                {{ __("Application status") }}
                            </p>

                            <FormControl
                                type="select"
                                v-model="selectedApplicantStatus"
                                :options="
                                    applicantStatusOptions
                                "
                                :disabled="
                                    savingApplicantStatus
                                "
                            />
                        </div>

                        <Button
                            variant="solid"
                            :loading="
                                savingApplicantStatus
                            "
                            :disabled="
                                savingApplicantStatus ||
                                selectedApplicantStatus ===
                                    applicant.data.status
                            "
                            @click="
                                saveApplicantStatus
                            "
                        >
                            {{ __("Save status") }}
                        </Button>
                    </div>

                    <div
                        v-if="applicantStatusSuccess"
                        class="mt-3 text-sm text-green-600"
                    >
                        {{ __("Status updated successfully.") }}
                    </div>

                    <div
                        v-if="applicantStatusError"
                        class="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
                    >
                        {{
                            applicantStatusError
                        }}
                    </div>
                </div>

                <!-- Next interview -->

                <div
                    v-if="
                        nextInterview &&
                        !currentOnboarding
                    "
                    class="mt-4 flex items-center gap-3 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3"
                >
                    <CalendarClock
                        class="h-5 w-5"
                    />

                    <div class="text-sm">
                        <span
                            class="font-medium text-ink-gray-9"
                        >
                            {{ __("Next up") }}:
                        </span>

                        {{
                            nextInterview.interview_type
                        }}
                        —
                        {{
                            formatInterviewTime(
                                nextInterview,
                            )
                        }}
                    </div>
                </div>

                <!-- Offer -->

                <div
                    v-if="latestOffer"
                    class="mt-3 flex items-center gap-2 text-sm text-ink-gray-6"
                >
                    {{ __("Offer") }}

                    <StatusBadge
                        :status="
                            latestOffer.status
                        "
                    />

                    <span>
                        {{
                            formatWhen(
                                latestOffer.offer_date,
                            )
                        }}
                    </span>
                </div>

                <!-- ========================================================= -->
                <!-- Documents                                                   -->
                <!-- ========================================================= -->

                <div
                    class="mt-5 rounded-xl border border-outline-gray-2 bg-white"
                >
                    <div
                        class="flex flex-col gap-3 border-b border-outline-gray-1 px-4 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                        <div
                            class="flex items-center gap-3"
                        >
                            <div
                                class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2"
                            >
                                <FileText
                                    class="h-5 w-5 text-ink-gray-7"
                                />
                            </div>

                            <div>
                                <h2
                                    class="text-sm font-semibold text-ink-gray-9"
                                >
                                    {{
                                        __("Documents")
                                    }}
                                </h2>

                                <p
                                    class="text-xs text-ink-gray-5"
                                >
                                    {{
                                        __(
                                            "CV, offer documents and other candidate files",
                                        )
                                    }}
                                </p>
                            </div>
                        </div>

                        <div
                            class="flex flex-wrap gap-2"
                        >
                            <Button
                                v-if="latestOffer"
                                variant="subtle"
                                @click="
                                    openDocumentUpload(
                                        'Offer',
                                    )
                                "
                            >
                                <template #prefix>
                                    <FilePlus2
                                        class="h-4 w-4"
                                    />
                                </template>

                                {{ __("Add offer") }}
                            </Button>

                            <Button
                                variant="solid"
                                @click="
                                    openDocumentUpload(
                                        'Other',
                                    )
                                "
                            >
                                <template #prefix>
                                    <Upload
                                        class="h-4 w-4"
                                    />
                                </template>

                                {{
                                    __("Add document")
                                }}
                            </Button>
                        </div>
                    </div>

                    <div
                        v-if="
                            documentsResource.loading &&
                            !displayedDocuments.length
                        "
                        class="p-8 text-center text-sm text-ink-gray-5"
                    >
                        {{
                            __(
                                "Loading documents…",
                            )
                        }}
                    </div>

                    <div
                        v-else-if="
                            displayedDocuments.length
                        "
                        class="divide-y divide-outline-gray-1"
                    >
                        <div
                            v-for="document in displayedDocuments"
                            :key="document.name"
                            class="flex items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-surface-gray-1"
                        >
                            <div
                                class="flex min-w-0 items-center gap-3"
                            >
                                <div
                                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2"
                                >
                                    <FileText
                                        class="h-4 w-4 text-ink-gray-6"
                                    />
                                </div>

                                <div class="min-w-0">
                                    <div
                                        class="flex flex-wrap items-center gap-2"
                                    >
                                        <p
                                            class="truncate text-sm font-medium text-ink-gray-9"
                                        >
                                            {{
                                                formatDocumentType(
                                                    document,
                                                )
                                            }}
                                        </p>

                                        <BBadge
                                            :theme="
                                                documentBadgeTheme(
                                                    document,
                                                )
                                            "
                                        >
                                            {{
                                                formatDocumentType(
                                                    document,
                                                )
                                            }}
                                        </BBadge>
                                    </div>

                                    <p
                                        class="truncate text-xs text-ink-gray-5"
                                    >
                                        {{
                                            document.file_name ||
                                            __(
                                                "Document",
                                            )
                                        }}
                                    </p>
                                </div>
                            </div>

                            <a
                                v-if="
                                    document.file_url
                                "
                                :href="
                                    document.file_url
                                "
                                target="_blank"
                                rel="noopener"
                                class="flex shrink-0 items-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9"
                            >
                                {{ __("Open") }}

                                <ExternalLink
                                    class="h-3.5 w-3.5"
                                />
                            </a>
                        </div>
                    </div>

                    <div
                        v-else
                        class="p-8 text-center"
                    >
                        <FileText
                            class="mx-auto h-8 w-8 text-ink-gray-5"
                        />

                        <p
                            class="mt-3 text-sm font-medium text-ink-gray-8"
                        >
                            {{ __("No documents") }}
                        </p>

                        <p
                            class="mt-1 text-xs text-ink-gray-5"
                        >
                            {{
                                __(
                                    "No documents are attached to this candidate yet.",
                                )
                            }}
                        </p>
                    </div>
                </div>

                <!-- ========================================================= -->
                <!-- Onboarding                                                 -->
                <!-- ========================================================= -->

                <div
                    v-if="currentOnboarding"
                    class="mt-5 rounded-lg border border-outline-gray-2 bg-white p-4"
                >
                    <div
                        class="flex items-center justify-between"
                    >
                        <h2
                            class="text-sm font-semibold uppercase tracking-wide text-ink-gray-6"
                        >
                            {{ __("Onboarding") }}
                        </h2>

                        <StatusBadge
                            :status="
                                currentOnboarding.boarding_status
                            "
                        />
                    </div>

                    <div
                        class="mt-3 space-y-1 text-sm text-ink-gray-7"
                    >
                        <p>
                            {{ __("Employee") }}:
                            <strong>
                                {{
                                    currentOnboarding.employee_name
                                }}
                            </strong>
                        </p>

                        <p
                            v-if="
                                currentOnboarding.date_of_joining
                            "
                        >
                            {{ __("Joining date") }}:
                            {{
                                currentOnboarding.date_of_joining
                            }}
                        </p>
                    </div>

                    <div
                        v-if="totalTasks"
                        class="mt-4"
                    >
                        <div
                            class="mb-2 flex justify-between text-sm"
                        >
                            <span>
                                {{ __("Progress") }}
                            </span>

                            <span>
                                {{ completedTasks }} /
                                {{ totalTasks }}
                            </span>
                        </div>

                        <div
                            class="h-2 overflow-hidden rounded bg-gray-200"
                        >
                            <div
                                class="h-full rounded bg-green-500 transition-all"
                                :style="{
                                    width: `${onboardingProgress}%`,
                                }"
                            ></div>
                        </div>
                    </div>

                    <div
                        v-if="onboardingTasks.length"
                        class="mt-5 space-y-2"
                    >
                        <h3
                            class="text-xs font-semibold uppercase tracking-wide text-ink-gray-6"
                        >
                            {{ __("Tasks") }}
                        </h3>

                        <div
                            v-for="task in onboardingTasks"
                            :key="task.task"
                            class="flex items-start gap-3 rounded-lg border border-outline-gray-2 p-3"
                        >
                            <CheckCircle2
                                v-if="
                                    task.status ===
                                    'Completed'
                                "
                                class="mt-0.5 h-5 w-5 text-green-600"
                            />

                            <Circle
                                v-else
                                class="mt-0.5 h-5 w-5 text-gray-400"
                            />

                            <div>
                                <p
                                    class="text-sm font-medium text-ink-gray-9"
                                >
                                    {{ task.name }}
                                </p>

                                <p
                                    class="text-xs text-ink-gray-5"
                                >
                                    {{
                                        task.status ||
                                        __("Pending")
                                    }}
                                </p>
                            </div>
                        </div>

                        <Button
                            variant="solid"
                            @click="openOnboarding"
                        >
                            {{
                                __("Open onboarding")
                            }}
                        </Button>
                    </div>
                </div>
            </div>

            <!-- ============================================================= -->
            <!-- Interview timeline                                             -->
            <!-- ============================================================= -->

            <div
                class="rounded-xl border border-outline-gray-2 bg-white p-5"
            >
                <div
                    class="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
                >
                    <div>
                        <h2
                            class="text-sm font-semibold uppercase tracking-wide text-ink-gray-6"
                        >
                            {{
                                __("Interview timeline")
                            }}
                        </h2>

                        <p
                            class="mt-1 text-xs text-ink-gray-5"
                        >
                            {{
                                __(
                                    "Scheduled interviews for this candidate",
                                )
                            }}
                        </p>
                    </div>

                    <Button
                        variant="solid"
                        @click="
                            openScheduleInterview
                        "
                    >
                        <template #prefix>
                            <Plus class="h-4 w-4" />
                        </template>

                        {{
                            __("Schedule interview")
                        }}
                    </Button>
                </div>

                <div
                    v-if="interviews.loading"
                    class="py-6 text-center text-sm text-ink-gray-5"
                >
                    {{ __("Loading…") }}
                </div>

                <ol
                    v-else-if="
                        interviews.data?.length
                    "
                    class="space-y-4"
                >
                    <li
                        v-for="interview in interviews.data"
                        :key="interview.name"
                        class="flex items-center justify-between gap-4 rounded-lg border border-outline-gray-2 p-4"
                    >
                        <div
                            class="flex min-w-0 items-center gap-3"
                        >
                            <div
                                class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2"
                            >
                                <CalendarClock
                                    class="h-4 w-4 text-ink-gray-7"
                                />
                            </div>

                            <div class="min-w-0">
                                <p
                                    class="font-medium text-ink-gray-9"
                                >
                                    {{
                                        interview.interview_type
                                    }}
                                </p>

                                <p
                                    class="text-xs text-ink-gray-5"
                                >
                                    {{
                                        formatInterviewTime(
                                            interview,
                                        )
                                    }}

                                    <span
                                        v-if="
                                            interview.designation
                                        "
                                    >
                                        ·
                                        {{
                                            interview.designation
                                        }}
                                    </span>
                                </p>
                            </div>
                        </div>

                        <div
                            class="flex shrink-0 items-center gap-3"
                        >
                            <StatusBadge
                                :status="
                                    interview.status
                                "
                            />

                            <Button
                                variant="subtle"
                                @click="
                                    openInterview(
                                        interview,
                                    )
                                "
                            >
                                {{ __("Open") }}
                            </Button>
                        </div>
                    </li>
                </ol>

                <p
                    v-else
                    class="py-8 text-center text-sm text-ink-gray-5"
                >
                    {{
                        __(
                            "No interviews scheduled yet.",
                        )
                    }}
                </p>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- Schedule interview dialog                                         -->
        <!-- ================================================================= -->

        <Dialog
            v-model="showScheduleInterview"
            :options="{
                title: __('Schedule interview'),
                size: 'md',
            }"
        >
            <template #body-content>
                <div class="space-y-5">
                    <!-- Candidate -->

                    <div
                        class="rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4"
                    >
                        <p
                            class="text-xs font-medium uppercase tracking-wide text-ink-gray-5"
                        >
                            {{ __("Candidate") }}
                        </p>

                        <p
                            class="mt-1 text-sm font-semibold text-ink-gray-9"
                        >
                            {{
                                applicant.data
                                    ?.applicant_name
                            }}
                        </p>

                        <p
                            class="mt-0.5 text-xs text-ink-gray-5"
                        >
                            {{
                                applicant.data
                                    ?.job_title
                            }}
                        </p>
                    </div>

                    <!-- Interview type -->

                    <FormControl
                        type="select"
                        :label="
                            __('Interview type')
                        "
                        v-model="
                            scheduleForm.interview_type
                        "
                        :options="
                            interviewTypeOptions
                        "
                        :disabled="
                            interviewTypes.loading ||
                            schedulingInterview
                        "
                        :placeholder="
                            interviewTypes.loading
                                ? __(
                                      'Loading interview types…',
                                  )
                                : __(
                                      'Select an interview type',
                                  )
                        "
                    />

                    <!-- Date -->

                    <FormControl
                        type="date"
                        :label="__('Date')"
                        v-model="
                            scheduleForm.scheduled_on
                        "
                        :disabled="
                            schedulingInterview
                        "
                    />

                    <!-- Times -->

                    <div
                        class="grid grid-cols-1 gap-4 sm:grid-cols-2"
                    >
                        <FormControl
                            type="time"
                            :label="__('From')"
                            v-model="
                                scheduleForm.from_time
                            "
                            :disabled="
                                schedulingInterview
                            "
                        />

                        <FormControl
                            type="time"
                            :label="__('To')"
                            v-model="
                                scheduleForm.to_time
                            "
                            :disabled="
                                schedulingInterview
                            "
                        />
                    </div>

                    <!-- Error -->

                    <div
                        v-if="
                            scheduleInterviewError
                        "
                        class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
                    >
                        {{
                            scheduleInterviewError
                        }}
                    </div>
                </div>
            </template>

            <template #actions>
                <div
                    class="flex justify-end gap-2"
                >
                    <Button
                        variant="subtle"
                        :disabled="
                            schedulingInterview
                        "
                        @click="
                            closeScheduleInterview
                        "
                    >
                        {{ __("Cancel") }}
                    </Button>

                    <Button
                        variant="solid"
                        :loading="
                            schedulingInterview
                        "
                        :disabled="
                            !scheduleForm.interview_type ||
                            !scheduleForm.scheduled_on ||
                            !scheduleForm.from_time ||
                            !scheduleForm.to_time
                        "
                        @click="
                            scheduleInterview
                        "
                    >
                        <template #prefix>
                            <CalendarClock
                                class="h-4 w-4"
                            />
                        </template>

                        {{
                            __("Schedule interview")
                        }}
                    </Button>
                </div>
            </template>
        </Dialog>

        <!-- ================================================================= -->
        <!-- Document upload dialog                                            -->
        <!-- ================================================================= -->

        <Dialog
            v-model="showDocumentUpload"
            :options="{
                title: __('Add candidate document'),
                size: 'md',
            }"
        >
            <template #body-content>
                <div class="space-y-5">
                    <FormControl
                        type="select"
                        :label="
                            __('Document type')
                        "
                        v-model="
                            selectedDocumentType
                        "
                        :options="documentTypes"
                    />

                    <div>
                        <label
                            class="mb-2 block text-sm font-medium text-ink-gray-8"
                        >
                            {{ __("File") }}
                        </label>

                        <FileUploader
                            :upload-args="{
                                doctype: 'Job Applicant',
                                docname:
                                    applicant.data
                                        ?.name,
                                private: true,
                            }"
                            @success="
                                onDocumentUploaded
                            "
                            @failure="
                                onDocumentUploadError
                            "
                        >
                            <template
                                #default="{
                                    progress,
                                    uploading,
                                    openFileSelector,
                                }"
                            >
                                <Button
                                    variant="subtle"
                                    :loading="
                                        uploading
                                    "
                                    @click="
                                        openFileSelector
                                    "
                                >
                                    <template #prefix>
                                        <Upload
                                            class="h-4 w-4"
                                        />
                                    </template>

                                    {{
                                        uploading
                                            ? `${__(
                                                  "Uploading…",
                                              )} ${progress}%`
                                            : __(
                                                  "Choose a file",
                                              )
                                    }}
                                </Button>
                            </template>
                        </FileUploader>
                    </div>

                    <div
                        v-if="uploadError"
                        class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
                    >
                        {{ uploadError }}
                    </div>
                </div>
            </template>

            <template #actions>
                <div
                    class="flex justify-end gap-2"
                >
                    <Button
                        variant="subtle"
                        @click="
                            closeDocumentUpload
                        "
                    >
                        {{ __("Close") }}
                    </Button>
                </div>
            </template>
        </Dialog>
    </BPage>
</template>

