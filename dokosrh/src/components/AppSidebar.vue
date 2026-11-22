<script setup>
import { computed, ref } from "vue";
import { BSidebarLink, BSidebarBrand, BIcon } from "dokos-ui";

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

function isVisible(item) {
	return !item.visible || item.visible(session);
}

function filterItems(items = []) {
	return items.filter(isVisible);
}

// Groups rendered as flat Configuration-style rows (no chevron, no nesting).
// "My Space" keeps its collapsible grouped layout, so it is excluded.
function isFlatGroup(item) {
	return isGroup(item) && item.storageKey !== "my-space";
}

// The flat category row navigates to the category's first destination.
function primaryRoute(item) {
	return item.items?.[0]?.route;
}

// Sections and links whose `visible` predicate returns false are filtered out.
// getSidebarSections() must be called at render time (not import time) because
// it invokes __() which is only available after the translation plugin runs.
const visibleSections = computed(() =>
	getSidebarSections()
		.filter(isVisible)
		.map((entry) => {
			if (entry.items) {
				return { ...entry, items: filterItems(entry.items) };
			}

			if (entry.groups) {
				return {
					...entry,
					groups: entry.groups.filter(isVisible).map((group) => ({
						...group,
						items: filterItems(group.items),
					})),
				};
			}

			return entry;
		}),
);

const mobileMenuOpen = ref(false);

const mobileLinks = computed(() => {
        const links = [];

        function addLink(item) {
                if (item?.route) links.push(item);
        }

        for (const entry of visibleSections.value) {
                if (isLink(entry)) {
                        addLink(entry);
                } else if (isGroup(entry)) {
                        entry.items?.forEach(addLink);
                } else if (isSection(entry)) {
                        for (const child of entry.groups || []) {
                                if (isLink(child)) {
                                        addLink(child);
                                } else {
                                        child.items?.forEach(addLink);
                                }
                        }
                }
        }

        return links;
});
</script>

<template>
        <div class="hidden md:contents">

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

		<!-- ── Section (visual divider, contains flat rows) ─────── -->
		<AppSidebarGroup
			v-if="isSection(entry)"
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

				<!-- Section child: flattened group (Configuration-style rows)
				     — category row first, then each destination as its own row -->
				<template v-else-if="isFlatGroup(child)">
					<div class="flex flex-col gap-0.5">
						<BSidebarLink
							:to="primaryRoute(child)"
							:icon="child.icon"
						>
							<span class="max-md:sr-only">
								{{ child.label }}
							</span>
						</BSidebarLink>
						<BSidebarLink
							v-for="(item, ii) in child.items"
							:key="ii"
							:to="item.route"
							:icon="item.icon"
						>
							{{ item.label }}
						</BSidebarLink>
					</div>
				</template>

				<!-- Section child: plain list of destinations, kept flat -->
				<div
					v-else-if="child.items"
					class="flex flex-col gap-0.5"
				>
					<BSidebarLink
						v-for="(item, ii) in child.items"
						:key="ii"
						:to="item.route"
						:icon="item.icon"
					>
						{{ item.label }}
					</BSidebarLink>
				</div>

			</template>
		</AppSidebarGroup>


		<!-- ── Standalone link ─────────────────────────────────── -->
		<BSidebarLink
			v-else-if="isLink(entry)"
			:to="entry.route"
			:icon="entry.icon"
		>
			<span class="max-md:sr-only">
				{{ entry.label }}
			</span>
		</BSidebarLink>


		<!-- ── Harmonised flat group (already Configuration-style) ─ -->
		<template v-else-if="isFlatGroup(entry)">
			<div class="flex flex-col gap-0.5">
				<BSidebarLink
					:to="primaryRoute(entry)"
					:icon="entry.icon"
				>
					<span class="max-md:sr-only">
						{{ entry.label }}
					</span>
				</BSidebarLink>
				<BSidebarLink
					v-for="(item, i) in entry.items"
					:key="i"
					:to="item.route"
					:icon="item.icon"
				>
					{{ item.label }}
				</BSidebarLink>
			</div>
		</template>


		<!-- ── My Space group (unchanged collapsible layout) ───── -->
		<AppSidebarGroup
			v-else-if="isGroup(entry)"
			:label="entry.label"
			:icon="entry.icon"
			:storage-key="entry.storageKey"
			:route-prefix="entry.routePrefix"
			:route-prefixes="entry.routePrefixes"
			:route-names="entry.routeNames"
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

	</template>


        </div>

        <!-- Barre de navigation mobile -->
        <div class="relative flex flex-1 items-stretch justify-around gap-1 md:hidden">
                <RouterLink
                        :to="{ name: 'Home' }"
                        class="flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-lg px-1 py-2 text-xs text-ink-gray-7 hover:bg-surface-gray-2"
                        aria-label="Accueil"
                >
                        <BIcon name="lucide-home" class="size-5" />
                        <span>Accueil</span>
                </RouterLink>

                <RouterLink
                        :to="{ name: 'MyLeave' }"
                        class="flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-lg px-1 py-2 text-xs text-ink-gray-7 hover:bg-surface-gray-2"
                        aria-label="Mon espace"
                >
                        <BIcon name="lucide-user" class="size-5" />
                        <span>Mon espace</span>
                </RouterLink>

                <button
                        type="button"
                        class="flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-lg px-1 py-2 text-xs text-ink-gray-7 hover:bg-surface-gray-2"
                        :aria-expanded="mobileMenuOpen"
                        aria-controls="dokosrh-mobile-menu"
                        :aria-label="mobileMenuOpen ? 'Fermer le menu' : 'Ouvrir le menu'"
                        @click="mobileMenuOpen = !mobileMenuOpen"
                >
                        <BIcon
                                :name="mobileMenuOpen ? 'lucide-x' : 'lucide-menu'"
                                class="size-5"
                        />
                        <span>Menu</span>
                </button>

                <div
                        v-if="mobileMenuOpen"
                        id="dokosrh-mobile-menu"
                        class="fixed inset-x-2 bottom-16 z-50 max-h-[70dvh] overflow-y-auto rounded-xl border border-outline-gray-2 bg-surface-base p-3 shadow-xl md:hidden"
                >
                        <div class="mb-2 flex items-center justify-between px-2">
                                <span class="font-semibold text-ink-gray-9">Menu</span>
                                <button
                                        type="button"
                                        class="rounded p-2 hover:bg-surface-gray-2"
                                        aria-label="Fermer le menu"
                                        @click="mobileMenuOpen = false"
                                >
                                        <BIcon name="lucide-x" class="size-5" />
                                </button>
                        </div>

                        <nav aria-label="Navigation mobile" class="flex flex-col gap-1">
                                <RouterLink
                                        v-for="(item, index) in mobileLinks"
                                        :key="`${String(item.route.name)}-${index}`"
                                        :to="item.route"
                                        class="flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm text-ink-gray-8 hover:bg-surface-gray-2"
                                        @click="mobileMenuOpen = false"
                                >
                                        <BIcon
                                                v-if="item.icon"
                                                :name="item.icon"
                                                class="size-5 shrink-0"
                                        />
                                        <span>{{ item.label }}</span>
                                </RouterLink>
                        </nav>
                </div>
        </div>

</template>
