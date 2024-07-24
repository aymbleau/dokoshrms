const routes = [
	{
		name: "ScanFormView",
		path: "/scan/new",
		component: () => import("@/views/scan/Form.vue"),
		props: route => ({ qrResult: route.query.qrResult && JSON.parse(route.query.qrResult) }),
	},
	{
		name: "TimesheetDetailView",
		path: "/scan/:id",
		component: () => import("@/views/scan/Form.vue"),
		props: true,
	},
]

export default routes
