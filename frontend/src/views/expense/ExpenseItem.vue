<template>
  <router-link :to="{ name: 'ExpenseDetailView', params: { id: doc.name } }">
    <div class="p-3.5 items-center justify-between border-b cursor-pointer" :key="doc.name">
      <div class="expense-item">
        <div>{{ doc.name }}:</div>
        <div class="flex flex-row justify-start items-center gap-2"> {{ formatCurrency(doc.grand_total, currency) }}</div>
        <div class="flex flex-row justify-end items-center gap-2">
          <Badge variant="outline" size="md">{{ doc.status }}</Badge>
          <FeatherIcon name="chevron-right" class="h-5 w-5 text-gray-500" />
        </div>
        <div class="text-xs font-normal text-gray-500">
          <span class="whitespace-nowrap">{{ doc.expense_date }}</span>
        </div>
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
