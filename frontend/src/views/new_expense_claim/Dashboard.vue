<template>
  <ion-page>
    <ion-content :fullscreen="true">
      <Form
        v-if="showNewExpenseForm"
        @addExpenseItem="addExpenseItem"
        @cancel="showNewExpenseForm = false"
      />
    </ion-content>
  </ion-page>
</template>

<script setup>
import { ref } from 'vue'
import { IonPage, IonContent } from '@ionic/vue'
import Form from './Form.vue'

const showNewExpenseForm = ref(true)
const expenseItems = ref([])

function addExpenseItem(item) {
  expenseItems.value.push(item)
  showNewExpenseForm.value = false
}
</script>