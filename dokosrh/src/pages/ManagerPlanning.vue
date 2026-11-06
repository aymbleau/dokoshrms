<script setup>
// Team planning for the Manager, hosted on /dokosrh/manager/planning.
//
// This is the exact same month view as the HR Roster (/dokosrh/roster), so shifts,
// holidays, approved leaves and pending leave requests are rendered by the same
// components (MonthView -> MonthViewTable) and stay in sync with the HR screen.
// Scope comes from the backend: get_employees() and hrms.api.roster.get_events()
// both apply _visible_employee_names(), so the grid is limited to the manager's
// own record plus their reports_to subtree.
//
// `no-shift-editing` only removes the shift WRITE affordances (create, edit,
// drag-drop, swap) because the Manager role holds no write permission on
// Shift Assignment. Leave approval/rejection stays fully enabled: leaveClicked()
// is untouched and hrms.api.dokosrh.approve_request / reject_request keep their
// own backend checks (_assert_can_approve -> leave_approver or HR Manager).
import MonthView from "@/components/roster/MonthView.vue";
</script>

<template>
	<BPage>
		<BHeader :title="__('Team Planning')" />
		<MonthView manager-planning />
	</BPage>
</template>
