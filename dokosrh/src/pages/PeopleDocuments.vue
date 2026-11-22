<script setup>
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import DocumentComplianceOverview from "@/components/people/DocumentComplianceOverview.vue";

const dashboard = {
        widgets: [
                {
                        type: "compliance",
                        resource: "hrms.api.dokosrh.get_hr_documents_overview",
                },
        ],
};
</script>

<template>
        <BPage>
                <BHeader :title="__('Documents')">
                        <template #title>
                                <div class="flex items-center gap-2">
                                        <AppBackButton :to="{ name: 'HR' }" />
                                        <AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('People'), route: { name: 'People', params: { tab: 'employees' } } }, { label: __('Documents') }]" />
                                </div>
                        </template>
                </BHeader>
                <div class="space-y-4">
                        <DocumentComplianceOverview :dashboard="dashboard" />
                </div>
        </BPage>
</template>
