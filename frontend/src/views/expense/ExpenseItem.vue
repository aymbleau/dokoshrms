<template>
  <router-link :to="{ name: 'ExpenseDetailView', params: { id: doc.name } }">
    <div class="p-3.5 items-center justify-between border-b cursor-pointer" :key="doc.name">
      <div class="expense-item">
        <div>{{ doc.employee }}:</div>
        <div class="flex flex-row justify-end items-center gap-2">
          <Badge
            variant="outline"{{ doc.status }}size="md"
            />
            <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
          </div>
        <div class="text-xs font-normal text-gray-500">
          <span> {{ formatCurrency(doc.grand_total, currency) }}</span>
          <span class="whitespace-pre"> &middot; </span>
          <span class="whitespace-nowrap">{{ doc.expense_date }}</span>
        </div>
        <pre class="text-xs">{{ doc }}</pre>
      </div>
    </div>
  </router-link>
</template>

<script setup>
import { computed, defineProps } from 'vue';
import { FeatherIcon, Badge } from 'frappe-ui';

import { getCompanyCurrency } from "@/data/currencies"
import { formatCurrency } from "@/utils/formatters"


const props = defineProps({
  doc: {
    type: Object,
    required: true
  }
});

const currency = computed(() => getCompanyCurrency(props.doc.company))
</script>
