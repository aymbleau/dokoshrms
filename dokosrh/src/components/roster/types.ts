// Shared types for the ported roster month-view (kept out of .vue files so they
// can be imported across components without importing a component module).

export type EmployeeFilters = {
	[K in "status" | "company" | "department" | "branch" | "designation"]?: string;
};

export type ShiftFilters = {
	[K in "shift_type" | "shift_location"]?: string;
};
