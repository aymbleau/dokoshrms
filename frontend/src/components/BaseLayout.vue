<template>
	<ion-page>
		<ion-header class="ion-no-border">
			<div class="w-full bg-white shadow-sm">
				<div class="max-w-7xl mx-auto px-4 py-4">
					<div class="flex flex-row justify-between items-center">

						<div class="flex items-center gap-2">
							<h2 class="text-xl font-bold text-gray-900">
								{{ props.pageTitle || __("Dokos HR") }}
							</h2>
						</div>


						<div class="flex items-center gap-4">

							<router-link
								:to="{ name: 'Notifications' }"
								class="relative flex items-center"
							>
								<FeatherIcon
									name="bell"
									class="h-6 w-6 text-gray-700"
								/>

								<span
									v-if="unreadNotificationsCount.data"
									class="absolute -top-1 -right-1 w-2 h-2 bg-red-600 rounded-full border border-white"
								>
								</span>

							</router-link>


							<router-link
								:to="{ name: 'Profile' }"
								class="flex items-center"
							>

								<Avatar
									:image="user.data.user_image"
									:label="user.data.first_name"
									size="xl"
								/>

							</router-link>

						</div>

					</div>
				</div>
			</div>
		</ion-header>


		<ion-content class="ion-no-padding">

			<div class="min-h-screen bg-gray-50">

				<div
					class="
						max-w-7xl
						mx-auto
						w-full
						px-4
						py-6
					"
				>

					<slot name="body"></slot>

				</div>

			</div>

		</ion-content>

	</ion-page>
</template>


<script setup>

import {
	IonHeader,
	IonContent,
	IonPage
} from "@ionic/vue"

import {
	FeatherIcon,
	Avatar
} from "frappe-ui"

import {
	unreadNotificationsCount
} from "@/data/notifications"

import {
	inject
} from "vue"


const user = inject("$user")


const props = defineProps({

	pageTitle: {

		type: String,

		required: false,

		default: "",

	},

})


const __ = inject("$translate")

</script>