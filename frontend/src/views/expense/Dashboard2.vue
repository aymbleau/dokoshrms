<template>
    <BaseLayout pageTitle="Expenses">
        <template #body>
            <div class="flex flex-col mt-7 mb-7 p-4 gap-7">
                <!-- <ExpenseSummary /> -->

                <div>
                    <div class="text-lg text-gray-800 font-bold">Recent Expenses</div>
                    <div class="flex flex-col bg-white rounded mt-5 overflow-auto">
                        <ExpenseItem :doc="expense" v-for="expense in listResource.data" />
                    </div>
                </div>
            </div>
        </template>
    </BaseLayout>
</template>

<script setup>
// import { ref, markRaw, onMounted } from 'vue';
import { createListResource } from 'frappe-ui';
import BaseLayout from '@/components/BaseLayout.vue';
//   import RequestList from '../../components/RequestList.vue';
//   import ExpenseSummary from '@/components/ExpenseSummary.vue';
import ExpenseItem from './ExpenseItem.vue';


const listResource = createListResource({
    auto: true,
    doctype: 'Expense',
    fields: ['name', 'employee', 'grand_total', 'status', 'expense_date', 'company'],
    orderBy: 'creation desc',
    start: 0,
    pageLength: 5
});

</script>
