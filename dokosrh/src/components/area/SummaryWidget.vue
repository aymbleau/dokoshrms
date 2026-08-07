<script setup>
defineProps({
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
});
</script>

<template>
        <div
                class="
                rounded-xl
                border
                border-[var(--area-line,theme(colors.outline.gray.2))]
                bg-[var(--area-tint,theme(colors.surface.white))]
                p-5
                transition
                hover:shadow-md
                "
        >
                <div class="flex items-start justify-between">

                        <div>

                                <p
                                        class="
                                        text-xs
                                        font-medium
                                        uppercase
                                        tracking-wide
                                        text-[var(--area-ink,theme(colors.ink.gray.5))]
                                        "
                                >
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
                                                loading || value === null || value === undefined
                                                ? "—"
                                                : value
                                        }}
                                </p>

                        </div>


                        <div
                                v-if="icon"
                                class="
                                flex
                                h-10
                                w-10
                                items-center
                                justify-center
                                rounded-full
                                bg-white/50
                                text-xl
                                "
                        >
                                {{ icon }}
                        </div>

                </div>


                <p
                        v-if="description"
                        class="mt-3 text-sm text-ink-gray-6"
                >
                        {{ description }}
                </p>


                <p
                        v-if="trend"
                        class="mt-2 text-sm font-medium text-green-600"
                >
                        {{ trend }}
                </p>

        </div>
</template>