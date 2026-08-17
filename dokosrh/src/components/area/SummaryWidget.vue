//#dokosrh/src/components/area/SummaryWidget.vue
<script setup>
import { FeatherIcon } from "frappe-ui";
import { useRouter } from "vue-router";

const router = useRouter();

const props = defineProps({
        label: { type: String, required: true },
        value: { type: [Number, String], default: null },
        loading: { type: Boolean, default: false },

        icon: {
                type: String,
                default: null,
        },

        description: {
                type: String,
                default: null,
        },

        trend: {
                type: String,
                default: null,
        },

        variant: {
                type: String,
                default: "default",
        },

        route: {
                type: [String, Object],
                default: null,
        },
});

function openRoute() {
        if (!props.route) return;
        router.push(props.route);
}
</script>

<template>
        <div class="
                        w-full
                        min-w-0
                        overflow-hidden
                        rounded-2xl
                        border
                        border-outline-gray-2
                        bg-surface-white
                        p-5
                        text-left
                        transition
                        hover:shadow-sm
                " :class="route ? 'cursor-pointer hover:border-outline-gray-3' : ''" @click="openRoute">
                <div class="flex min-w-0 items-start justify-between gap-3">
                        <div class="min-w-0 flex-1">
                                <p class="truncate text-sm font-medium text-ink-gray-5">
                                        {{ label }}
                                </p>

                                <p class="
                                                mt-2
                                                truncate
                                                text-3xl
                                                font-bold
                                                tabular-nums
                                                text-ink-gray-9
                                        ">
                                        {{
                                                loading ||
                                                        value === null ||
                                                        value === undefined
                                                        ? "—"
                                                        : value
                                        }}
                                </p>

                                <p v-if="description" class="mt-1 truncate text-xs text-ink-gray-5">
                                        {{ description }}
                                </p>

                                <p v-if="trend" class="mt-2 truncate text-xs font-medium text-ink-gray-6">
                                        {{ trend }}
                                </p>
                        </div>

                        <div v-if="icon" class="
                                        flex
                                        h-10
                                        w-10
                                        shrink-0
                                        items-center
                                        justify-center
                                        rounded-xl
                                        bg-surface-gray-2
                                ">
                                <FeatherIcon :name="icon" class="h-5 w-5" />
                        </div>
                </div>
        </div>
</template>