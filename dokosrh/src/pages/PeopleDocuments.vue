<script setup>
import DocumentComplianceOverview from "@/components/people/DocumentComplianceOverview.vue";

const dashboard = {
        widgets: [
                {
                        type: "compliance",
                        resource: "hrms.api.documents.get_hr_documents_overview",
                },
        ],
};
</script>

<template>
        <BPage>
                <div class="space-y-4">
                        <DocumentComplianceOverview :dashboard="dashboard" />
                </div>
        </BPage>
</template>