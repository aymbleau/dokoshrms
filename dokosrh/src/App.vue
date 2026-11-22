<script setup>
// Dokos RH shell wired to the dokos-ui BLayout sidebar/topbar slots.
// The visible chrome (left sidebar + topbar) is provided here and rendered by
// each page's <BPage> (which mounts a BLayout); the sidebar collapses to a
// bottom tab bar on mobile via dokos-ui's BLayout CSS.
import { provideNavContents, provideTopBarContents } from "dokos-ui";
import { ToastProvider } from "frappe-ui";
import AppSidebar from "@/components/AppSidebar.vue";
import AppTopBar from "@/components/AppTopBar.vue";
import ProfileSettingsDialog from "@/components/profile/ProfileSettingsDialog.vue";
import { showProfileSettings } from "@/data/profileSettings";

provideNavContents(AppSidebar);
provideTopBarContents(AppTopBar);
</script>

<template>
	<router-view />
	<ProfileSettingsDialog v-model="showProfileSettings" />
	<ToastProvider />
</template>
