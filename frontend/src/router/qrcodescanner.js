const routes = [
	{
		name: "ScanFormView",
		path: "/scan/new",
		component: () => import("@/views/scan/Form.vue"),
	},
	{
		name: "timeSheetDetailView",
		path: "/scan/:id",
		props: true,
		component: () => import("@/views/scan/Form.vue"),
	},
]

export default routes
