<script setup>
import { computed } from "vue";
import { BSidebarLink, BSidebarBrand } from "dokos-ui";

import { session } from "@/data/session";
import { useUserMenu } from "@/data/userMenu";
import { getSidebarSections } from "@/data/sidebar";

import AppSidebarGroup from "@/components/AppSidebarGroup.vue";

const logoUrl = "/assets/hrms/images/dokos-hr-logo.svg";
const { options } = useUserMenu();

// ---------------------------------------------------------------------------
// Classification helpers — keep template logic minimal.
// ---------------------------------------------------------------------------

function isSection(item) {
	return item.section === true;
}

function isGroup(item) {
	return !!item.storageKey && !item.section;
}

function isLink(item) {
	return !!item.route;
}

// Sections whose `visible` predicate returns false are filtered out.
// getSidebarSections() must be called at render time (not import time) because
// it invokes __() which is only available after the translation plugin runs.
const visibleSections = computed(() =>
	getSidebarSections().filter((s) => {
		if (!isSection(s)) return true;
		return s.visible ? s.visible(session) : true;
	}),
);
</script>

<template>

	<!-- ========================================================= -->
	<!-- BRAND                                                     -->
	<!-- ========================================================= -->

	<BSidebarBrand :title="session.user?.full_name" :options="options">
		<template #logo>
			<img :src="logoUrl" alt="" class="h-7" />
		</template>

		{{ session.user?.full_name }}
	</BSidebarBrand>


	<!-- ========================================================= -->
	<!-- NAVIGATION                                                -->
	<!-- ========================================================= -->

	<template v-for="(entry, idx) in visibleSections" :key="idx">

		<!-- ── Standalone link ─────────────────────────────────── -->
		<BSidebarLink
			v-if="isLink(entry)"
			:to="entry.route"
			:icon="entry.icon"
		>
			<span class="max-md:sr-only">
				{{ entry.label }}
			</span>
		</BSidebarLink>


		<!-- ── Group (no section wrapper) ──────────────────────── -->
		<AppSidebarGroup
			v-else-if="isGroup(entry)"
			:label="entry.label"
			:icon="entry.icon"
			:storage-key="entry.storageKey"
			:route-prefix="entry.routePrefix"
			:route-prefixes="entry.routePrefixes"
		>
			<BSidebarLink
				v-for="(item, i) in entry.items"
				:key="i"
				:to="item.route"
				:icon="item.icon"
			>
				{{ item.label }}
			</BSidebarLink>
		</AppSidebarGroup>


		<!-- ── Section (visual divider, contains groups) ───────── -->
		<AppSidebarGroup
			v-else-if="isSection(entry)"
			:label="entry.label"
			:icon="entry.icon"
			:storage-key="entry.storageKey"
			section
		>
			<template v-for="(child, ci) in entry.groups" :key="ci">

				<!-- Section child: standalone link -->
				<BSidebarLink
					v-if="isLink(child)"
					:to="child.route"
					:icon="child.icon"
				>
					{{ child.label }}
				</BSidebarLink>

				<!-- Section child: nested group -->
				<AppSidebarGroup
					v-else-if="isGroup(child)"
					:label="child.label"
					:icon="child.icon"
					:storage-key="child.storageKey"
					:route-prefix="child.routePrefix"
					:route-prefixes="child.routePrefixes"
				>
					<BSidebarLink
						v-for="(item, ii) in child.items"
						:key="ii"
						:to="item.route"
						:icon="item.icon"
					>
						{{ item.label }}
					</BSidebarLink>
				</AppSidebarGroup>

			</template>
		</AppSidebarGroup>

	</template>

</template>
