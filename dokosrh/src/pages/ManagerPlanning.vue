<script setup>
// Team planning for the Manager, hosted on /dokosrh/manager/planning.
//
// This is the exact same month view as the HR Roster (/dokosrh/roster), so shifts,
// holidays, approved leaves and pending leave requests are rendered by the same
// components (MonthView -> MonthViewTable) and stay in sync with the HR screen.
// The manager-specific employee and event endpoints apply the same explicit
// scope: the signed-in employee plus their reports_to subtree, even when they
// also hold an HR role with broader access elsewhere.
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
