<script setup>
// Dokos RH topbar (dokos-ui BLayout top slot): logo + current user.
import { RouterLink } from "vue-router";
import { BAvatar } from "dokos-ui";
import { session } from "@/data/session";

// Served by Frappe at runtime from hrms/public/images; kept as a runtime string
// so Vite doesn't try to resolve it as a bundled asset at build time.
const logoUrl = "/assets/hrms/images/dokos-hr-logo.svg";
</script>

<template>
	<RouterLink
		to="/"
		class="flex items-center gap-2 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-500"
	>
		<img :src="logoUrl" alt="" class="h-7" />
		<span class="sr-only">{{ __("Dokos RH") }}</span>
	</RouterLink>

	<div class="ml-auto flex items-center gap-3">
		<span v-if="session.user" class="max-sm:sr-only text-sm text-gray-700">
			{{ session.user.full_name }}
		</span>
		<BAvatar
			v-if="session.user"
			:label="session.user.full_name"
			:image="session.user.user_image"
			size="sm"
		/>
	</div>
</template>
