import { toast } from "frappe-ui";

export { default as dayjs } from "@/utils/dayjs";

// frappe-ui 1.0's `toast` still accepts the legacy object form used here
// (title/text/icon/iconClasses/timeout); `position` is set globally on the
// <ToastProvider /> mounted in App.vue.
export const raiseToast = (type: "success" | "error", message: string) => {
	if (type === "success")
		return toast({
			title: "Success",
			text: message,
			icon: "lucide-check-circle",
			position: "bottom-right",
			iconClasses: "text-ink-green-7",
		});

	const div = document.createElement("div");
	div.innerHTML = message;
	// strip html tags
	const text =
		div.textContent || div.innerText || "Failed to perform action. Please try again later.";
	toast({
		title: "Error",
		text: text,
		icon: "lucide-alert-circle",
		position: "bottom-right",
		iconClasses: "text-ink-red-7",
		timeout: 7,
	});
};

export const goTo = (path: string) => {
	window.location.href = path;
};
