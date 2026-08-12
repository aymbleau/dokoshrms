<script setup>
import { FeatherIcon } from "frappe-ui";
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";

defineProps({
    area: {
        type: Object,
        required: true,
    },

    showBack: {
        type: Boolean,
        default: false,
    },

    summaryItems: {
        type: Array,
        default: () => [],
    },

    loading: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(["refresh", "action", "back"]);
</script>

<template>
    <div
        class="relative overflow-hidden rounded-2xl border border-outline-gray-2 bg-surface-white"
    >
        <!-- Decorative shapes -->
        <div
            class="absolute -right-20 -top-24 h-64 w-64 rounded-full bg-blue-50"
        ></div>

        <div
            class="absolute -bottom-28 right-24 h-48 w-48 rounded-full bg-purple-50"
        ></div>

        <div class="relative px-5 py-6 sm:px-7 sm:py-7">

            <!-- HEADER -->
            <div
                class="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between"
            >

                <!-- TITLE -->
                <div class="max-w-2xl">
                    <div class="mb-3 flex items-center gap-3">
                        <div
                            class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600"
                        >
                            <FeatherIcon
                                :name="area.header?.icon || 'layers'"
                                class="h-5 w-5"
                            />
                        </div>

                        <span
                            class="text-xs font-semibold uppercase tracking-wider text-blue-600"
                        >
                            {{ area.header?.eyebrow || area.label }}
                        </span>
                    </div>

                    <h1
                        class="text-2xl font-bold tracking-tight text-gray-900 sm:text-3xl"
                    >
                        {{ area.label }}
                    </h1>

                    <p
                        v-if="area.header?.description"
                        class="mt-2 max-w-xl text-sm leading-6 text-gray-500 sm:text-base"
                    >
                        {{ area.header.description }}
                    </p>
                </div>

                <!-- ACTIONS -->
                <div
                    v-if="showBack || area.header?.actions?.length"
                    class="flex flex-wrap gap-2"
                >
                    <!-- BACK -->
                    <Button
                        v-if="showBack"
                        appearance="minimal"
                        size="sm"
                        @click="emit('back')"
                    >
                        <template #prefix>
                            <FeatherIcon
                                name="arrow-left"
                                class="h-4 w-4"
                            />
                        </template>

                        {{ __("Dashboard") }}
                    </Button>

                    <!-- HEADER ACTIONS -->
                    <Button
                        v-for="action in area.header.actions"
                        :key="action.key"
                        :appearance="
                            action.primary ? 'solid' : 'minimal'
                        "
                        @click="
                            action.key === 'refresh'
                                ? emit('refresh')
                                : emit('action', action)
                        "
                    >
                        <template #prefix>
                            <FeatherIcon
                                v-if="action.icon"
                                :name="action.icon"
                                class="h-4 w-4"
                            />
                        </template>

                        {{ action.label }}
                    </Button>
                </div>
            </div>

            <!-- KPI -->
            <div
                v-if="summaryItems.length"
                class="mt-6 border-t border-outline-gray-2 pt-6"
            >
                <AreaSummaryRow
                    :items="summaryItems"
                    :loading="loading"
                />
            </div>
        </div>
    </div>
</template>