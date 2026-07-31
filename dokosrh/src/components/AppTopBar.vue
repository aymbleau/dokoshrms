<script setup>
// Dokos RH topbar (dokos-ui BLayout top slot). The logo and user menu live in
// the sidebar brand on desktop; on mobile the sidebar collapses to a bottom bar
// and hides the brand, so the topbar carries the user menu via the avatar.
import { Dropdown } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import { session } from "@/data/session";
import { useUserMenu } from "@/data/userMenu";

const { options } = useUserMenu();
</script>

<template>
	<!-- Mobile only: on desktop the identity + menu live in the sidebar brand. -->
	<div v-if="session.user" class="ml-auto md:hidden">
		<Dropdown :options="options">
			<button
				type="button"
				:aria-label="session.user.full_name"
				class="flex items-center rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			>
				<BAvatar
					:label="session.user.full_name"
					:image="session.user.user_image"
					size="sm"
				/>
			</button>
		</Dropdown>
	</div>
</template>
