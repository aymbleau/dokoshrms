<script setup>
import AppIcon from "@/components/AppIcon.vue";
import AppCard from "@/components/AppCard.vue";
import { useRouter } from "vue-router";
import { computed } from "vue";

const props = defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], default: 0 },
  icon: { type: [Object, String], default: null },
  description: { type: String, default: null },
  trend: { type: String, default: null },
  loading: { type: Boolean, default: false },
  route: { type: [String, Object], default: null },
  clickable: { type: Boolean, default: false },
  variant: { type: String, default: "default", validator: (v) => ["default", "compact", "filled", "subtle", "bordered"].includes(v) },
});

const emit = defineEmits(["click"]);
const router = useRouter();

const isInteractive = computed(() => !!props.route || props.clickable);

const displayValue = computed(() => {
  if (props.loading || props.value === null || props.value === undefined) return "—";
  return props.value;
});

function handleClick() {
	if (!isInteractive.value) return;

  if (props.route) {
    router.push(props.route);
  }
  emit("click");
}

const cardClasses = computed(() => {
  const base = "transition duration-200";
  const variants = {
    default: `!bg-[var(--surface-white)] ${isInteractive.value ? "hover:shadow-lg hover:-translate-y-1" : ""}` ,
    compact: "!bg-surface-gray-2 text-center",
    filled: "!bg-surface-gray-2",
    subtle: `!bg-[var(--surface-white)] ${isInteractive.value ? "hover:border-outline-gray-3" : ""}`,
    bordered: "!bg-[var(--surface-white)] border border-outline-gray-2 rounded-2xl",
  };
  const interactive = isInteractive.value ? "cursor-pointer" : "";
  return `${base} ${variants[props.variant]} ${interactive}`;
});

const contentClasses = computed(() => {
  if (props.variant === "compact") return "p-3";
  if (props.variant === "bordered") return "p-5";
  return "p-5";
});

const valueClasses = computed(() => {
  if (props.variant === "compact") return "mt-1 text-2xl font-semibold text-ink-gray-9";
  if (props.variant === "filled") return "mt-1 text-2xl font-semibold text-ink-gray-9";
  return "mt-2 truncate text-3xl font-bold tabular-nums text-ink-gray-9";
});

const labelClasses = computed(() => {
  if (props.variant === "compact") return "text-xs text-ink-gray-5";
  if (props.variant === "filled") return "truncate text-xs font-medium text-ink-gray-5";
  if (props.variant === "bordered") return "truncate text-sm font-medium text-ink-gray-5";
  return "text-sm font-medium text-ink-gray-5 truncate";
});
</script>

<template>
  <AppCard
    :class="cardClasses"
    @click="handleClick"
    :role="isInteractive ? 'button' : undefined"
    :tabindex="isInteractive ? 0 : undefined"
    @keydown.enter.prevent="handleClick"
    @keydown.space.prevent="handleClick"
  >
    <div class="flex flex-col items-center justify-between gap-3" :class="contentClasses">
      <div class="min-w-0 w-full" :class="props.variant === 'compact' ? 'text-center' : ''">
        <p :class="labelClasses">{{ label }}</p>

        <p :class="valueClasses">
          {{ displayValue }}
        </p>

        <p v-if="description && props.variant !== 'compact'" class="mt-1 truncate text-xs text-ink-gray-5">
          {{ description }}
        </p>

        <p v-if="trend" class="mt-2 truncate text-xs font-medium text-ink-gray-6">
          {{ trend }}
        </p>
      </div>

      <div
        v-if="icon && props.variant !== 'compact' && props.variant !== 'filled'"
        class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-surface-gray-2"
      >
        <AppIcon :name="icon" class="h-6 w-6 text-ink-gray-7" aria-hidden="true" />
      </div>
    </div>
  </AppCard>
</template>
