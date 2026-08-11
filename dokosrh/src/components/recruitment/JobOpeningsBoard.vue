<script setup>
defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});
</script>

<template>
    <div
        class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center"
    >
        <p class="text-sm font-medium text-ink-gray-7">
            {{ __("Job openings") }}
        </p>

        <p class="mt-1 text-sm text-ink-gray-5">
            {{ __("Job openings board coming soon.") }}
        </p>
    </div>
</template>
