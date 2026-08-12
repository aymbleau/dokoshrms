<script setup>
import { useRouter } from "vue-router";
import { FeatherIcon } from "frappe-ui";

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

        if (typeof props.route === "string") {
                router.push(props.route);
        } else {
                router.push(props.route);
        }
}
</script>

<template>
        <div
                class="
                        rounded-2xl
                        border
                        border-outline-gray-2
                        bg-surface-white
                        p-5
                        transition
                "
                :class="props.route
                        ? 'cursor-pointer hover:shadow-sm hover:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3'
                        : 'hover:shadow-sm'"
                :role="props.route ? 'button' : undefined"
                :tabindex="props.route ? 0 : undefined"
                @click="openRoute"
                @keydown.enter="openRoute"
                @keydown.space.prevent="openRoute"
        >
                <div class="flex items-start justify-between gap-3">
                        <div class="min-w-0">
                                <p class="text-sm font-medium text-ink-gray-5">
                                        {{ label }}
                                </p>

                                <p
                                        class="
                                                mt-2
                                                text-3xl
                                                font-bold
                                                tabular-nums
                                                text-ink-gray-9
                                        "
                                >
                                        {{
                                                loading ||
                                                value === null ||
                                                value === undefined
                                                        ? "—"
                                                        : value
                                        }}
                                </p>

                                <p
                                        v-if="description"
                                        class="mt-1 text-xs text-ink-gray-5"
                                >
                                        {{ description }}
                                </p>

                                <p
                                        v-if="trend"
                                        class="mt-2 text-xs font-medium text-ink-gray-6"
                                >
                                        {{ trend }}
                                </p>
                        </div>

                        <div
                                v-if="icon"
                                class="
                                        flex
                                        h-10
                                        w-10
                                        shrink-0
                                        items-center
                                        justify-center
                                        rounded-xl
                                        bg-surface-gray-2
                                        text-lg
                                "
                        >
                                <FeatherIcon :name="icon" class="h-5 w-5" />
                        </div>
                </div>
        </div>
</template>