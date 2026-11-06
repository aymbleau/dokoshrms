<script setup>
import { ref, watch } from "vue";
import { useRoute } from "vue-router";
import { BIcon } from "dokos-ui";
import { ChevronRight } from "lucide-vue-next";

const props = defineProps({
        label: {
                type: String,
                required: true,
        },

        icon: {
                type: [String, Function],
                default: undefined,
        },

        storageKey: {
                type: String,
                required: true,
        },

        routePrefix: {
                type: String,
                default: "",
        },

        // Multiple prefixes for groups that span several areas.
        routePrefixes: {
                type: Array,
                default: undefined,
        },

        routeNames: {
                type: Array,
                default: () => [],
        },

        // Section = conteneur visuel qui ne possède pas
        // son propre système d'ouverture/fermeture.
        section: {
                type: Boolean,
                default: false,
        },
});

const route = useRoute();

const STORAGE = `dokosrh-sidebar-group:${props.storageKey}`;

function isActive() {
        if (props.routeNames.includes(route.name)) return true;
        const prefixes = props.routePrefixes || (props.routePrefix ? [props.routePrefix] : []);
        return prefixes.some((p) => route.path.startsWith(p));
}

const saved = localStorage.getItem(STORAGE);

const open = ref(
        saved === null
                ? isActive()
                : saved === "1",
);

watch(open, (value) => {
        localStorage.setItem(
                STORAGE,
                value ? "1" : "0",
        );
});

watch(
        () => route.path,
        () => {
                if (isActive()) {
                        open.value = true;
                }
        },
);

const contentId = `sidebar-group-${props.storageKey}`;

function toggle() {
        open.value = !open.value;
}
</script>

<template>

        <!-- ========================================================= -->
        <!-- SECTION                                                  -->
        <!-- ========================================================= -->

        <div
                v-if="section"
                :data-area="storageKey"
                class="w-full"
        >
                <button
                        type="button"
                        class="mb-1 flex w-full items-center gap-2 rounded px-2 pt-4 pb-1 text-xs font-semibold uppercase tracking-wide text-ink-gray-5 transition-colors hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                        :aria-expanded="open"
                        :aria-controls="contentId"
                        @click="toggle"
                >
                        <BIcon
                                v-if="icon"
                                :name="icon"
                                class="size-4 shrink-0"
                                aria-hidden="true"
                        />

                        <span class="flex-1 text-left">
                                {{ label }}
                        </span>

                        <ChevronRight
                                aria-hidden="true"
                                class="size-3 shrink-0 transition-transform motion-reduce:transition-none"
                                :class="{ 'rotate-90': open }"
                        />
                </button>

                <div
                        v-show="open"
                        :id="contentId"
                        class="flex flex-col gap-0.5"
                >
                        <slot />
                </div>
        </div>

        <!-- ========================================================= -->
        <!-- GROUPE NORMAL                                             -->
        <!-- ========================================================= -->

        <div
                v-else
                :data-area="storageKey"
                class="w-full"
        >
                <button
                        type="button"
                        class="flex w-full items-center gap-2 rounded px-2 py-2 text-base text-ink-gray-7 transition-colors hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                        :aria-expanded="open"
                        :aria-controls="contentId"
                        @click="toggle"
                >
                        <BIcon
                                v-if="icon"
                                :name="icon"
                                class="size-4 shrink-0 text-[var(--area-ink,currentColor)]"
                                aria-hidden="true"
                        />

                        <span class="flex-1 text-left">
                                {{ label }}
                        </span>

                        <ChevronRight
                                aria-hidden="true"
                                class="size-4 shrink-0 text-ink-gray-5 transition-transform motion-reduce:transition-none"
                                :class="{
                                        'rotate-90': open,
                                }"
                        />
                </button>

                <div
                        v-show="open"
                        :id="contentId"
                        class="ml-3 flex flex-col gap-0.5 border-l border-[var(--area-line,theme(colors.outline.gray.2))] py-0.5 pl-1.5"
                >
                        <slot />
                </div>
        </div>

</template>
