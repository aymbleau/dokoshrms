<script setup>
import { computed, onMounted, ref } from "vue";
import { BAvatar, BButton, BHeader, BPage } from "dokos-ui";
import { Pencil } from "lucide-vue-next";

import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import ProfileSettingsDialog from "@/components/profile/ProfileSettingsDialog.vue";
import SectionCard from "@/components/SectionCard.vue";
import { employeeResource, session, userResource } from "@/data/session";
import { profileSettings } from "@/data/profileSettings";

const showEditDialog = ref(false);
const loading = ref(true);

function getUserField(fieldname) {
  return profileSettings.data?.user?.fields?.find(
    (field) => field.fieldname === fieldname,
  );
}

function getEmployeeField(fieldname) {
  for (const tab of profileSettings.data?.employee_tabs || []) {
    const field = tab.fields?.find((field) => field.fieldname === fieldname);
    if (field) return field;
  }
  return null;
}

function getFieldValue(field) {
  if (!field) return null;

  if (field.value !== undefined && field.value !== null) {
    return field.value;
  }

  if (field.source === "user") {
    return userResource.data?.[field.fieldname];
  }

  return employeeResource.data?.[field.fieldname];
}

function formatDateIfNeeded(field, value) {
  if (!value) return "—";

  if (field?.fieldtype === "Date") {
    try {
      return new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
      }).format(new Date(`${value}T00:00:00`));
    } catch {
      return value;
    }
  }

  return value;
}

const firstName = computed(
  () => getFieldValue(getUserField("first_name")) || "",
);

const lastName = computed(
  () => getFieldValue(getUserField("last_name")) || "",
);

const fullName = computed(() => {
  const value =
    getFieldValue(getUserField("full_name")) ||
    `${firstName.value} ${lastName.value}`.trim();

  return value || __("My profile");
});

const email = computed(
  () =>
    getFieldValue(getUserField("email")) ||
    getFieldValue(getEmployeeField("company_email")) ||
    "—",
);

const avatarImage = computed(
  () => getFieldValue(getUserField("user_image")) || null,
);

const initials = computed(() => {
  const parts = fullName.value
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2);

  return parts.map((part) => part.charAt(0).toUpperCase()).join("") || "?";
});

const designation = computed(() => {
  const field = getEmployeeField("designation");
  return field ? getFieldValue(field) : null;
});

const department = computed(() => {
  const field = getEmployeeField("department");
  return field ? getFieldValue(field) : null;
});

const identitySubtitle = computed(() => {
  const values = [designation.value, department.value].filter(Boolean);
  return values.length ? values.join(" · ") : null;
});

const personalFields = computed(() => {
  const fields = [
    getUserField("gender"),
    getUserField("birth_date"),
    getUserField("location"),
    getUserField("bio"),
  ].filter(Boolean);

  return fields.map((field) => ({
    ...field,
    value: formatDateIfNeeded(field, getFieldValue(field)),
  }));
});

const contactFields = computed(() => {
  const fields = [
    getUserField("email"),
    getUserField("phone"),
    getUserField("mobile_no"),
  ].filter(Boolean);

  return fields.map((field) => ({
    ...field,
    value: formatDateIfNeeded(field, getFieldValue(field)),
  }));
});

const professionalFields = computed(() => {
  const fields = [
    getEmployeeField("company"),
    getEmployeeField("department"),
    getEmployeeField("designation"),
    getEmployeeField("reports_to"),
    getEmployeeField("branch"),
  ].filter(Boolean);

  return fields.map((field) => ({
    ...field,
    value: formatDateIfNeeded(field, getFieldValue(field)),
  }));
});

function openEdit() {
  showEditDialog.value = true;
}

async function loadProfile() {
  loading.value = true;

  try {
    await profileSettings.fetch();

    // NOTE: userResource is intentionally NOT reloaded here. It backs the
    // global session (roles, isManager/isHR) driving the sidebar; reloading it
    // on mount transiently nulls its data and hides the Manager section.
    // The session is already resolved by the router guards.
    await employeeResource.reload?.();
  } finally {
    loading.value = false;
  }
}

async function onSaved() {
  await loadProfile();
}

onMounted(loadProfile);
</script>

<template>
  <BPage>
    <BHeader :title="__('My profile')">
      <template #title>
        <div class="flex items-center gap-2">
        <AppBackButton :to="{ name: 'Home' }" />
        <AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('My profile') }]" />
        </div>
      </template>
      <template #actions>
      <div class="flex items-center gap-2">

        <BButton
          variant="subtle"
          :disabled="loading"
          leading-icon="lucide-pencil"
          @click="openEdit"
        >
          {{ __("Edit") }}
        </BButton>
      </div>
      </template>
    </BHeader>

    <div class="mx-auto w-full max-w-5xl py-6">
      <div v-if="loading" class="space-y-4">
        <div
			class="h-32 animate-pulse rounded-5 border border-outline-gray-1 bg-surface-gray-1"
        />

        <div class="grid gap-4 lg:grid-cols-[1fr_280px]">
          <div
			class="h-64 animate-pulse rounded-5 border border-outline-gray-1 bg-surface-gray-1"
          />
          <div
			class="h-64 animate-pulse rounded-5 border border-outline-gray-1 bg-surface-gray-1"
          />
        </div>
      </div>

      <div v-else class="space-y-6">
        <!-- Identity Header -->
		<div class="rounded-5 border border-outline-gray-1 bg-surface-white px-5 py-4 sm:px-6 sm:py-5">
          <div class="flex items-center gap-4">
            <BAvatar :image="avatarImage" :label="initials" size="xl" />

            <div class="min-w-0 flex-1">
              <h2 class="text-xl font-semibold text-ink-gray-9">{{ fullName }}</h2>

              <p class="mt-1 text-sm text-ink-gray-6">{{ email }}</p>

              <p v-if="identitySubtitle" class="mt-1 text-sm text-ink-gray-5">
                {{ identitySubtitle }}
              </p>
            </div>

            </div>
        </div>

        <!-- Main content + Sidebar -->
        <div class="grid gap-6 lg:grid-cols-[1fr_280px]">
          <!-- Main Content -->
          <div class="space-y-6">
            <!-- Personal information -->
            <SectionCard :title="__('Personal information')">
              <div class="grid gap-4 sm:grid-cols-2">
                <div
                  v-for="field in personalFields"
                  :key="field.fieldname"
                  class="flex flex-col gap-1"
                >
                  <dt class="text-sm text-ink-gray-5">{{ field.label }}</dt>
                  <dd class="text-sm font-medium text-ink-gray-9 break-words">
                    {{ field.value }}
                  </dd>
                </div>

                <div
                  v-if="!personalFields.length"
                  class="col-span-full text-center text-sm text-ink-gray-5 py-8"
                >
                  —
                </div>
              </div>
            </SectionCard>

            <!-- Contact information -->
            <SectionCard :title="__('Contact information')">
              <div class="grid gap-4 sm:grid-cols-2">
                <div
                  v-for="field in contactFields"
                  :key="field.fieldname"
                  class="flex flex-col gap-1"
                >
                  <dt class="text-sm text-ink-gray-5">{{ field.label }}</dt>
                  <dd class="text-sm font-medium text-ink-gray-9 break-words">
                    {{ field.value }}
                  </dd>
                </div>

                <div
                  v-if="!contactFields.length"
                  class="col-span-full text-center text-sm text-ink-gray-5 py-8"
                >
                  —
                </div>
              </div>
            </SectionCard>

            <!-- Professional information -->
            <SectionCard :title="__('Professional information')">
              <div class="grid gap-4 sm:grid-cols-2">
                <div
                  v-for="field in professionalFields"
                  :key="field.fieldname"
                  class="flex flex-col gap-1"
                >
                  <dt class="text-sm text-ink-gray-5">{{ field.label }}</dt>
                  <dd class="text-sm font-medium text-ink-gray-9 break-words">
                    {{ field.value }}
                  </dd>
                </div>

                <div
                  v-if="!professionalFields.length"
                  class="col-span-full text-center text-sm text-ink-gray-5 py-8"
                >
                  —
                </div>
              </div>
            </SectionCard>
          </div>

          <!-- Sidebar: Organization -->
          <aside class="lg:w-80 shrink-0 space-y-6">
            <SectionCard :title="__('Organization')">
              <div class="space-y-4">
                <div
                  v-for="field in professionalFields"
                  :key="field.fieldname"
                  class="flex flex-col gap-1"
                >
                  <dt class="text-xs text-ink-gray-5">{{ field.label }}</dt>
                  <dd class="text-sm font-medium text-ink-gray-9 break-words">
                    {{ field.value }}
                  </dd>
                </div>

                <div
                  v-if="!professionalFields.length"
                  class="text-center text-sm text-ink-gray-5 py-8"
                >
                  —
                </div>
              </div>
            </SectionCard>
          </aside>
        </div>
      </div>
    </div>

    <ProfileSettingsDialog
      v-model="showEditDialog"
      @saved="onSaved"
    />
  </BPage>
</template>
