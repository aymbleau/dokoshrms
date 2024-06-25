const routes = [
	{
		path: "/dashboard/expense/new",
		name: "NewExpenseClaimDashboard",
		component: () => import("@/views/expense/Form.vue"),
	},
	{
		path: "/dashboard/expense/:id",
		name: "ExpenseDetailView",
		props: true,
		component: () => import("@/views/expense/Form.vue"),
	},
]

export default routes
